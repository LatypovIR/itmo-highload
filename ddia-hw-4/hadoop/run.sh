#!/usr/bin/env bash
set -euo pipefail

case "${1:-}" in
    plain)    combiner=() ;;
    combined) combiner=(-combiner "python3 reducer.py") ;;
    *) echo "usage: run.sh plain|combined OUTPUT_PATH" >&2; exit 2 ;;
esac
output=${2:?provide a new HDFS output path}

cd /work
hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-*.jar \
    -files mapper.py,reducer.py \
    -input /events/input.csv -output "$output" \
    -mapper "python3 mapper.py" \
    "${combiner[@]}" \
    -reducer "python3 reducer.py"
hdfs dfs -cat "$output/part-*"
