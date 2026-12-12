EVENTS = 4_000_000
TYPES = ("view", "click", "add_to_cart", "purchase", "refund")


def main():
    for i in range(1, EVENTS + 1):
        if i % 100_000 == 0:
            print("broken,row")
            continue

        kind = TYPES[i % len(TYPES)]
        day = 1 + i % 28
        cents = i % 10_000 if kind in ("purchase", "refund") else 0
        print(
            f"{i:016d},{i % 100_000 + 1},{kind},2026-10-{day:02d}T12:00:00Z,"
            f"{cents // 100}.{cents % 100:02d}"
        )


if __name__ == "__main__":
    main()
