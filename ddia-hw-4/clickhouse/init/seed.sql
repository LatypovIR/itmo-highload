DROP TABLE IF EXISTS events_load SYNC;
CREATE TABLE events_load AS events;

INSERT INTO events_load
WITH
    rand() % 100 AS bucket,
    multiIf(bucket < 60, 'view', bucket < 85, 'click', bucket < 94, 'add_to_cart',
            bucket < 99, 'purchase', 'refund') AS kind
SELECT
    toDateTime('2026-09-01 00:00:00', 'UTC') + toIntervalSecond(cityHash64(number) % (91 * 86400)),
    kind,
    1 + cityHash64(number, 1) % 100000,
    ['BR', 'DE', 'IN', 'RU', 'US'][1 + cityHash64(number, 2) % 5],
    if(kind IN ('view', 'click'), 0, round(randLogNormal(3, 1), 2))
FROM numbers(10000000)
SETTINGS max_threads = 4;

EXCHANGE TABLES events AND events_load;
DROP TABLE events_load SYNC;
