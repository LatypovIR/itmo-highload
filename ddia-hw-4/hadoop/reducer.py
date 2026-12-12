import sys
from decimal import Decimal
from itertools import groupby


def main():
    rows = (line.rstrip("\n").split("\t") for line in sys.stdin)
    for kind, group in groupby(rows, key=lambda row: row[0]):
        count = 0
        total = Decimal(0)
        for _, n, amount in group:
            count += int(n)
            total += Decimal(amount)

        print(f"{kind}\t{count}\t{total}")


if __name__ == "__main__":
    main()
