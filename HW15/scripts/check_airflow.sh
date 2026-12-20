#!/usr/bin/env bash
set -euo pipefail
export AIRFLOW_UID=$(id -u)
day=$(date -u -d yesterday +%Y%m%d)
source=storage/input/wine_20261221.csv
target="storage/input/wine_$day.csv"
if [[ "$source" != "$target" ]]; then cp "$source" "$target"; fi
docker compose up -d
for attempt in {1..90}; do
  if curl -fsS http://127.0.0.1:8080/health >/tmp/airflow-health.json &&
     docker compose exec -T airflow airflow dags list 2>/dev/null | grep -q wine_chemistry_etl; then
    cat /tmp/airflow-health.json
    break
  fi
  sleep 5
done
docker compose exec -T airflow airflow dags unpause wine_chemistry_etl
for attempt in {1..90}; do
  if docker compose exec -T airflow python - "$day" <<'PY'
import sys
from pathlib import Path
from airflow.models import DagRun, TaskInstance
from airflow.utils.session import create_session
day = sys.argv[1]
with create_session() as session:
    runs = session.query(DagRun).filter_by(dag_id="wine_chemistry_etl", state="success").all()
    for run in runs:
        if run.execution_date.strftime("%Y%m%d") == day:
            tasks = session.query(TaskInstance).filter_by(dag_id=run.dag_id, run_id=run.run_id).all()
            assert {t.task_id: t.state for t in tasks} == dict.fromkeys(
                ["wait_for_file", "extract", "transform", "load"], "success"
            )
            print("Successful scheduled DAG:", run.run_id, [(t.task_id, t.state) for t in tasks])
            break
    else:
        sys.exit(1)
import sqlite3
with sqlite3.connect("/opt/airflow/storage/warehouse.sqlite") as db:
    count = db.execute("SELECT COUNT(*) FROM wine WHERE day=?", (day,)).fetchone()[0]
    assert count == 3, count
    print("SQLite rows:", count)
assert Path(f"/opt/airflow/storage/processed/{day}_summary.json").is_file()
PY
  then exit 0; fi
  sleep 5
done
echo "DAG did not complete successfully" >&2
exit 1
