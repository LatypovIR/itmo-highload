from random import Random
from time import perf_counter

from redis import Redis


def main():
    client = Redis(host="redis", decode_responses=True)
    random = Random(42)
    reads = 0
    start = perf_counter()
    for writes in range(1, 50_001):
        player = f"player-{writes % 5000:04d}"
        client.zadd("leaderboard", {player: random.randrange(1_000_000)})
        if writes % 10 == 0:
            client.zrevrange("leaderboard", 0, 9, withscores=True)
            reads += 1
        if writes % 10_000 == 0:
            print(f"writes={writes} reads={reads} players={client.zcard('leaderboard')}")

    elapsed = perf_counter() - start
    operations = writes + reads
    print(f"operations={operations} elapsed={elapsed:.3f}s rate={operations / elapsed:.0f} ops/s")


if __name__ == "__main__":
    main()
