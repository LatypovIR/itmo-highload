#!/usr/bin/env bash
set -euo pipefail

until hdfs dfsadmin -report -live 2>/dev/null | grep -q '^Live datanodes (3)'; do
    sleep 2
done
hdfs dfsadmin -safemode wait
hdfs dfs -mkdir -p /events
if ! hdfs dfs -test -e /events/input.csv; then
    python3 /work/generate.py | hdfs dfs -put -f - /events/input.csv
fi
