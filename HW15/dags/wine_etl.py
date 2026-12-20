"""Ежедневный DAG: файл -> проверка -> очистка -> SQLite."""

from datetime import UTC, datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.sensors.filesystem import FileSensor

from wine_mlops import etl

with DAG(
    "wine_chemistry_etl",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["itmo", "wine", "etl"],
) as dag:
    wait = FileSensor(
        task_id="wait_for_file",
        fs_conn_id="fs_default",
        filepath="wine_{{ ds_nodash }}.csv",
        mode="reschedule",
        poke_interval=60,
        timeout=3600,
    )
    ex = PythonOperator(
        task_id="extract",
        python_callable=etl.extract,
        op_kwargs={"day": "{{ ds_nodash }}", "root": "/opt/airflow/storage"},
    )
    tr = PythonOperator(
        task_id="transform",
        python_callable=etl.transform,
        op_kwargs={"day": "{{ ds_nodash }}", "root": "/opt/airflow/storage"},
    )
    ld = PythonOperator(
        task_id="load",
        python_callable=etl.load,
        op_kwargs={"day": "{{ ds_nodash }}", "root": "/opt/airflow/storage"},
    )
    wait >> ex >> tr >> ld
