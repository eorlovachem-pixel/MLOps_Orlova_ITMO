import ast
from pathlib import Path


def test_daily_dag():
    tree = ast.parse(Path("dags/wine_etl.py").read_text(encoding="utf-8"))
    options = [kw for kw in ast.walk(tree) if isinstance(kw, ast.keyword)]
    assert {ast.literal_eval(k.value) for k in options if k.arg == "task_id"} == {
        "wait_for_file",
        "extract",
        "transform",
        "load",
    }
    assert [ast.literal_eval(k.value) for k in options if k.arg == "schedule"] == ["@daily"]
    tasks = [ast.literal_eval(k.value) for k in options if k.arg == "op_kwargs"]
    assert tasks == [{"day": "{{ ds_nodash }}", "root": "/opt/airflow/storage"}] * 3
