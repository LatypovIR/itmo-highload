import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from confluent_kafka import Consumer, KafkaException, TopicPartition


class ConsumerMonitor:
    def __init__(self, client: Consumer, db_uri: str):
        self.client = client
        self.db_uri = db_uri

    def read_offsets(self) -> tuple[int, int]:
        topic = self.client.list_topics("events", timeout=5).topics["events"]
        if topic.error:
            raise KafkaException(topic.error)

        partitions = [TopicPartition("events", p) for p in topic.partitions]
        total = lag = 0
        for partition in self.client.committed(partitions, timeout=5):
            if partition.error:
                raise KafkaException(partition.error)

            start, end = self.client.get_watermark_offsets(partition, timeout=5)
            total += end - start
            lag += end - max(start, partition.offset)

        return total, lag

    def report(self):
        total, lag = self.read_offsets()
        with closing(sqlite3.connect(self.db_uri, uri=True)) as db:
            db_rows = db.execute("SELECT count(*) FROM events").fetchone()[0]

        committed = total - lag
        filled = 20 * committed // total if total else 0
        bar = ("#" * filled).ljust(20, ".")
        now = datetime.now(UTC).strftime("%H:%M:%S UTC")
        print(f"{now} [{bar}]  events={total}  db={db_rows}  committed={committed}  lag={lag}")

    def run(self, interval, stopped):
        print(f"Monitoring events-processor every {interval}s. Press Ctrl+C to stop.")
        while not stopped.is_set():
            try:
                self.report()
            except (KafkaException, sqlite3.OperationalError) as error:
                print(f"Could not read metrics: {error}")

            stopped.wait(interval)
