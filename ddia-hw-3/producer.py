import json
import os
import random
import socket
import time
from dataclasses import dataclass

from confluent_kafka import Producer

from models import PRODUCER_CONFIG, Event
from shutdown import stop_on_signal


@dataclass
class ProducerStats:
    generated: int = 0
    acknowledged: int = 0
    failed: int = 0

    def on_delivery(self, error, _message):
        if error:
            self.failed += 1
            print(f"delivery failed: {error}")
        else:
            self.acknowledged += 1

    def report(self):
        print(f"generated={self.generated} acked={self.acknowledged} failed={self.failed}")


class EventProducer:
    def __init__(self, client: Producer, rate: float, key_mode: str):
        self.client = client
        self.rate = rate
        self.key_mode = key_mode
        self.stats = ProducerStats()
        self.pod = socket.gethostname()
        session = f"{self.pod}-{time.time_ns():x}"
        self.users = [f"{session}-{i}" for i in range(3)]
        self.seq = dict.fromkeys(self.users, 0)

    def next_event(self) -> Event:
        user = random.choice(self.users)
        self.seq[user] += 1
        make_event = Event.make_poison if random.random() < 0.02 else Event.make_random
        event = make_event(user_id=user, seq=self.seq[user])
        self.stats.generated += 1
        return event

    def send(self, event: Event) -> None:
        key = event.user_id if self.key_mode == "user_id" else None
        value = json.dumps(event.to_dict())
        while True:
            try:
                self.client.produce(
                    "events", key=key, value=value, on_delivery=self.stats.on_delivery
                )
                break
            except BufferError:
                self.client.poll(0.1)

        self.client.poll(0)

    def run(self, stopped):
        print(f"Starting {self.pod} at {self.rate:g} events/s with KEY_MODE={self.key_mode}")
        next_send = time.monotonic()
        next_report = next_send + 5

        try:
            while not stopped.is_set() and not self.stats.failed:
                self.send(self.next_event())
                now = time.monotonic()
                if now >= next_report:
                    self.stats.report()
                    next_report = now + 5

                next_send = max(next_send + 1 / self.rate, now)
                stopped.wait(next_send - now)
        finally:
            print("Flushing buffered events to Kafka")
            self.client.flush()
            self.stats.report()

        if self.stats.failed:
            raise SystemExit(1)


def main() -> None:
    rate = float(os.environ["RATE"])
    key_mode = os.environ["KEY_MODE"]

    if rate <= 0 or key_mode not in ("user_id", "none"):
        raise ValueError("invalid producer configuration")

    stopped = stop_on_signal()
    client = Producer({**PRODUCER_CONFIG, "sticky.partitioning.linger.ms": 0})
    EventProducer(client, rate, key_mode).run(stopped)


if __name__ == "__main__":
    main()
