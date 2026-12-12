import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation

TYPES = {"view", "click", "add_to_cart", "purchase", "refund"}


def main():
    for line in sys.stdin:
        try:
            event_id, user_id, kind, timestamp, raw_amount = line.rstrip("\n").split(",")
            amount = Decimal(raw_amount)
            if not event_id or not user_id.isdigit() or kind not in TYPES or not amount.is_finite():
                raise ValueError("invalid event")
            datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, InvalidOperation):
            print("reporter:counter:Input,BadRows,1", file=sys.stderr)
            continue

        print(f"{kind}\t1\t{amount}")


if __name__ == "__main__":
    main()
