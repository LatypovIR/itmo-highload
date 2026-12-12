#!/usr/bin/env bash
set -euo pipefail

client=(clickhouse-client --password "$(cat /docker-entrypoint-initdb.d/.default)")
rows=$("${client[@]}" -q 'SELECT count() FROM events')
if [[ $rows == 0 ]]; then
    "${client[@]}" --multiquery --queries-file /work/init/seed.sql
fi
