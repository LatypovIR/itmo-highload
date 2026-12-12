#!/bin/sh
set -eu
exec clickhouse-client --user analyst_ro --password "$(cat /docker-entrypoint-initdb.d/.analyst_ro)" "$@"
