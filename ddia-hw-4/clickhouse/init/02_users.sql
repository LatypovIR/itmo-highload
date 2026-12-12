CREATE USER IF NOT EXISTS analyst_ro IDENTIFIED WITH sha256_hash BY '__ANALYST_HASH__';
GRANT SELECT ON default.events TO analyst_ro;

CREATE SETTINGS PROFILE IF NOT EXISTS analyst_limits
SETTINGS readonly = 1, max_memory_usage = 2000000000, max_execution_time = 30
TO analyst_ro;

CREATE QUOTA IF NOT EXISTS analyst_hourly KEYED BY user_name
FOR INTERVAL 1 HOUR MAX queries = 100 TO analyst_ro;
