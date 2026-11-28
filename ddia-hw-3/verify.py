#!/usr/bin/env python3
import argparse
import json
import os
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime

from confluent_kafka import Consumer, KafkaError, KafkaException, TopicPartition

from models import BROKERS, DB_PATH, Event
from monitor import ConsumerMonitor
from shutdown import stop_on_signal

DB_URI = f"file:{DB_PATH}?mode=ro"


@dataclass(frozen=True)
class EventRecord:
    event_id: str
    user_id: str
    seq: int
    origin: tuple[str, int, int] | None
    poison: bool


def read_partition(client, partition: TopicPartition):
    next_offset, end = client.get_watermark_offsets(partition, timeout=10)
    if next_offset == end:
        return

    partition.offset = next_offset
    client.assign([partition])
    while next_offset < end:
        msg = client.poll(15)
        if msg is None:
            raise TimeoutError(f"reading {partition.topic}[{partition.partition}]")

        error = msg.error()
        if error:
            if error.code() == KafkaError._PARTITION_EOF and msg.offset() >= end:
                return
            raise KafkaException(error)

        if msg.offset() >= end:
            return

        yield msg, Event.from_dict(json.loads(msg.value()))
        next_offset = msg.offset() + 1


def read_events(client, topic):
    metadata = client.list_topics(topic, timeout=10).topics[topic]
    if metadata.error:
        raise KafkaException(metadata.error)

    for number in metadata.partitions:
        yield from read_partition(client, TopicPartition(topic, number))


def dlt_origin(msg):
    headers = dict(msg.headers() or [])
    if not headers.get("reason"):
        return None

    try:
        topic = (headers.get("topic") or b"").decode()
        return topic, int(headers["partition"]), int(headers["offset"])
    except (KeyError, TypeError, ValueError):
        return None


class EventVerifier:
    def __init__(self, client: Consumer, db: sqlite3.Connection):
        self.client = client
        self.db = db
        self.source: dict[str, EventRecord] = {}
        self.last_seq: dict[str, int] = defaultdict(int)
        self.received_ids: set[str] = set()
        self.received_sequences: dict[str, set[int]] = defaultdict(set)
        self.db_rows = 0
        self.dead_ids: set[str] = set()
        self.invalid = 0
        self.duplicates = 0
        self.out_of_order = 0

    def read_source(self):
        print("Reading source records from the events topic")
        for msg, event in read_events(self.client, "events"):
            origin = (msg.topic(), msg.partition(), msg.offset())
            event_id = str(event.event_id)
            self.source[event_id] = EventRecord(
                event_id, event.user_id, event.seq, origin, event.is_poison
            )
            self.last_seq[event.user_id] = max(self.last_seq[event.user_id], event.seq)

    def check_delivery(self, record: EventRecord):
        self.received_ids.add(record.event_id)
        self.received_sequences[record.user_id].add(record.seq)

        if self.source.get(record.event_id) != record:
            self.invalid += 1

    def check_dead_letters(self):
        print("Checking events and headers in events.dlt")
        for msg, event in read_events(self.client, "events.dlt"):
            event_id = str(event.event_id)
            self.check_delivery(
                EventRecord(event_id, event.user_id, event.seq, dlt_origin(msg), poison=True)
            )
            self.dead_ids.add(event_id)

    def check_db(self):
        print("Checking SQLite for gaps, duplicates and out-of-order events")
        highest_saved = defaultdict(int)
        rows = self.db.execute("""
            SELECT event_id, user_id, seq, topic, partition, offset, duplicates
            FROM events ORDER BY rowid
        """)
        for event_id, user_id, seq, topic, partition, offset, repeats in rows:
            origin = (topic, partition, offset)
            self.check_delivery(EventRecord(event_id, user_id, seq, origin, poison=False))

            if seq < highest_saved[user_id]:
                self.out_of_order += 1
            else:
                highest_saved[user_id] = seq

            self.db_rows += 1
            self.duplicates += repeats

    def report(self):
        gaps = 0
        for user_id, last in sorted(self.last_seq.items()):
            missing = len(set(range(1, last + 1)) - self.received_sequences[user_id])
            gaps += missing
            print(f"{user_id}  seq=1..{last}  gaps={missing}")

        lost = len(self.source.keys() - self.received_ids)
        print(f"events={len(self.source)}  db={self.db_rows}  dlt={len(self.dead_ids)}")
        print(
            f"gaps={gaps}  lost={lost}  invalid={self.invalid}  "
            f"duplicates={self.duplicates}  out_of_order={self.out_of_order}"
        )

        if gaps or lost or self.invalid:
            raise SystemExit(1)


def verify(client, db):
    verifier = EventVerifier(client, db)
    verifier.read_source()
    verifier.check_dead_letters()
    verifier.check_db()
    verifier.report()


def parse_args():
    parser = argparse.ArgumentParser(
        description="Verify Kafka events or monitor consumer progress."
    )
    parser.add_argument(
        "--watch",
        nargs="?",
        const=5,
        type=int,
        metavar="SECONDS",
        help="monitor progress at this interval in seconds (default: 5)",
    )
    args = parser.parse_args()
    if args.watch is not None and args.watch < 1:
        parser.error("--watch interval must be at least 1 second")

    return args


def main() -> None:
    args = parse_args()
    print(os.environ["GITHUB_LOGIN"], datetime.now(UTC).isoformat(timespec="seconds"))
    config = {
        "bootstrap.servers": BROKERS,
        "group.id": "events-processor" if args.watch else "verify",
        "enable.auto.commit": False,
        "enable.partition.eof": True,
    }
    with closing(Consumer(config)) as client:
        if args.watch:
            ConsumerMonitor(client, DB_URI).run(args.watch, stop_on_signal())
        else:
            with closing(sqlite3.connect(DB_URI, uri=True)) as db:
                verify(client, db)


if __name__ == "__main__":
    main()
