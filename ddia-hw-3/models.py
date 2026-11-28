import random
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

DB_PATH = "/data/events.db"
BROKERS = "kafka-1:9092,kafka-2:9092,kafka-3:9092"
PRODUCER_CONFIG = {"bootstrap.servers": BROKERS, "acks": "all", "enable.idempotence": True}


class EventType(StrEnum):
    PAGE_VIEW = "page_view"
    ADD_TO_CART = "add_to_cart"
    PURCHASE = "purchase"


@dataclass(frozen=True)
class Event:
    event_id: UUID
    user_id: str
    type: EventType
    seq: int
    produced_at: datetime
    payload: object

    def __post_init__(self) -> None:
        if self.seq < 1:
            raise ValueError("seq below 1")

    @property
    def is_poison(self) -> bool:
        return isinstance(self.payload, dict) and self.payload.get("poison") is True

    def to_dict(self) -> dict:
        return {
            "event_id": str(self.event_id),
            "user_id": self.user_id,
            "type": self.type.value,
            "seq": self.seq,
            "produced_at": self.produced_at.isoformat(),
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Event":
        return cls(
            event_id=UUID(data["event_id"]),
            user_id=data["user_id"],
            type=EventType(data["type"]),
            seq=data["seq"],
            produced_at=datetime.fromisoformat(data["produced_at"]),
            payload=data["payload"],
        )

    @staticmethod
    def make_random(
        *,
        event_id: UUID | None = None,
        user_id: str | None = None,
        type: EventType | None = None,
        seq: int | None = None,
        produced_at: datetime | None = None,
        payload: object = None,
    ) -> "Event":
        if payload is None:
            payload = {"item": random.randint(1, 1000), "poison": False}

        return Event(
            event_id=event_id if event_id is not None else uuid4(),
            user_id=user_id if user_id is not None else str(uuid4()),
            type=type if type is not None else random.choice(list(EventType)),
            seq=seq if seq is not None else 1,
            produced_at=produced_at if produced_at is not None else datetime.now(UTC),
            payload=payload,
        )

    @staticmethod
    def make_poison(
        *,
        event_id: UUID | None = None,
        user_id: str | None = None,
        type: EventType | None = None,
        seq: int | None = None,
        produced_at: datetime | None = None,
        payload: object = None,
    ) -> "Event":
        event = Event.make_random(
            event_id=event_id,
            user_id=user_id,
            type=type,
            seq=seq,
            produced_at=produced_at,
            payload=payload,
        )
        payload = event.payload if isinstance(event.payload, dict) else {"value": event.payload}
        return replace(event, payload={**payload, "poison": True})
