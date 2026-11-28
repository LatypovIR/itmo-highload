import json
import os
import socket
import sqlite3
import time
from contextlib import closing, contextmanager

from confluent_kafka import Consumer, KafkaException, Message, Producer, TopicPartition

from models import BROKERS, DB_PATH, PRODUCER_CONFIG, Event
from shutdown import stop_on_signal

CONSUMER_CONFIG = {
    "bootstrap.servers": BROKERS,
    "group.id": "events-processor",
    "enable.auto.commit": False,
    "enable.auto.offset.store": False,
    "auto.offset.reset": "earliest",
    "session.timeout.ms": 6000,
    "heartbeat.interval.ms": 1500,
    "partition.assignment.strategy": "roundrobin",
}


@contextmanager
def make_db():
    with closing(sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY, user_id TEXT, seq INTEGER, pod TEXT,
                topic TEXT, partition INTEGER, offset INTEGER, duplicates INTEGER DEFAULT 0
            )
        """)
        yield db


def log_assignment(client, partitions):
    try:
        offsets = client.committed(partitions, timeout=10)
    except KafkaException as error:
        print(f"assignment offsets unavailable: {error}")
        return

    for p in offsets:
        offset = p.offset if p.offset >= 0 else "earliest"
        print(f"assigned p{p.partition} next={offset}")


class EventConsumer:
    def __init__(self, client: Consumer, db: sqlite3.Connection, delay: float):
        self.client = client
        self.db = db
        self.delay = delay
        self.pod = socket.gethostname()
        self.dlt_producer = Producer(PRODUCER_CONFIG)
        self.pending: dict[int, TopicPartition] = {}

    def write_db(self, msg: Message, event: Event) -> None:
        if event.is_poison:
            raise ValueError("poison payload")

        self.db.execute(
            """
            INSERT INTO events (event_id, user_id, seq, pod, topic, partition, offset)
            VALUES (:event_id, :user_id, :seq, :pod, :topic, :partition, :offset)
            ON CONFLICT(event_id) DO UPDATE SET duplicates = duplicates + 1
            """,
            {
                "event_id": str(event.event_id),
                "user_id": event.user_id,
                "seq": event.seq,
                "pod": self.pod,
                "topic": msg.topic(),
                "partition": msg.partition(),
                "offset": msg.offset(),
            },
        )

    def mark_as_dead(self, msg: Message, reason: str) -> None:
        def delivered(error, _):
            if error:
                raise KafkaException(error)

        headers = {
            "reason": reason,
            "topic": msg.topic(),
            "partition": str(msg.partition()),
            "offset": str(msg.offset()),
        }
        self.dlt_producer.produce(
            "events.dlt", key=msg.key(), value=msg.value(), headers=headers, on_delivery=delivered
        )
        self.dlt_producer.flush()

    def process(self, msg: Message) -> bool:
        event = Event.from_dict(json.loads(msg.value()))
        for _ in range(3):
            time.sleep(self.delay)
            try:
                self.write_db(msg, event)
                return False
            except ValueError as error:
                reason = str(error)

        self.mark_as_dead(msg, reason)
        return True

    def commit(self, offsets):
        if not offsets:
            return

        try:
            committed = self.client.commit(offsets=list(offsets), asynchronous=False)
        except KafkaException as error:
            print(f"commit failed: {error}")
            return

        for p in committed:
            if p.error:
                print(f"commit {p.partition} failed: {p.error}")
            else:
                print(f"commit p{p.partition} next={p.offset}")
                del self.pending[p.partition]

    def on_revoke(self, _client, _partitions):
        self.commit(self.pending.values())
        self.pending.clear()

    def run(self, stopped):
        print(
            f"{self.pod}: subscribing to events (group=events-processor, delay={self.delay * 1000:g} ms)"
        )
        self.client.subscribe(
            ["events"],
            on_assign=log_assignment,
            on_revoke=self.on_revoke,
            on_lost=lambda *_: self.pending.clear(),
        )

        while not stopped.is_set():
            msg = self.client.poll(0.5)

            if msg is None:
                self.commit(self.pending.values())
                continue

            if error := msg.error():
                print(error)
                if error.fatal():
                    raise KafkaException(error)
                continue

            sent_to_dlt = self.process(msg)
            offset = TopicPartition(msg.topic(), msg.partition(), msg.offset() + 1)
            self.pending[offset.partition] = offset

            if sent_to_dlt or offset.offset % 50 == 0:
                self.commit([offset])


def main() -> None:
    stopped = stop_on_signal()
    delay = float(os.environ["PROCESSING_DELAY_MS"]) / 1000
    with make_db() as db, closing(Consumer(CONSUMER_CONFIG)) as client:
        EventConsumer(client, db, delay).run(stopped)


if __name__ == "__main__":
    main()
