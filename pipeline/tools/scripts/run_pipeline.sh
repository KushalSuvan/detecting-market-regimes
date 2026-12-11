#!/usr/bin/env bash
set -euo pipefail


ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

cd "$ROOT"
export LAKE_ROOT="${LAKE_ROOT:-$ROOT/data}"
PYTHON="${PYTHON:-.venv/bin/python}"
PUSHGATEWAY="${PUSHGATEWAY:-localhost:9091}"
mkdir -p logs

ts() { date -u +%Y-%m-%dT%H:%M:%SZ; }


push() {
  {
    echo "lakehouse_task_duration_seconds $2"
    echo "lakehouse_task_failed $3"
    [ "$3" = 0 ] && echo "lakehouse_task_last_success_timestamp_seconds $(date +%s)"
  } | curl -s --max-time 3 --data-binary @- "http://$PUSHGATEWAY/metrics/job/lakehouse/task/$1" >/dev/null || true
}

exec 9>"logs/.pipeline.lock"
if ! flock -n 9; then
  echo "$(ts) already running, skipping"
  exit 0
fi


start=$(date +%s)
for job in bronze silver gold maintenance; do
  echo "$(ts) start $job"
  t0=$(date +%s)
  if ! "$PYTHON" "lakehouse/$job.py" > "logs/$job.last.log" 2>&1; then
    push "$job" $(( $(date +%s) - t0 )) 1
    echo "$(ts) FAILED $job, see logs/$job.last.log"
    exit 1
  fi
  push "$job" $(( $(date +%s) - t0 )) 0
  [ "$job" = bronze ] && find "$LAKE_ROOT/landing" -name '*.part' -mmin +30 -delete
done


echo "lakehouse_lake_bytes $(du -sb "$LAKE_ROOT" | cut -f1)" \
  | curl -s --max-time 3 --data-binary @- "http://$PUSHGATEWAY/metrics/job/lakehouse/task/storage" >/dev/null || true
echo "$(ts) pipeline ok in $(( $(date +%s) - start ))s"