import sqlite3
from pathlib import Path

from wine_mlops.etl import extract, load, transform


def test_etl_idempotent(tmp_path):
    root = tmp_path
    inp = root / "input"
    inp.mkdir()
    (inp / "wine_20261221.csv").write_text(
        "sample_id,alcohol,malic_acid,total_phenols\n"
        "s1,12.0,1.0,2.0\ns1,12.0,1.0,2.0\ns2,13.0,2.0,3.0\n"
        "s3,NaN,1.0,2.0\n"
    )
    assert Path(extract("20261221", str(root))).exists()
    report = transform("20261221", str(root))
    assert report["read"] == 4 and report["valid"] == 2
    assert load("20261221", str(root))["loaded"] == 2
    load("20261221", str(root))
    with sqlite3.connect(root / "warehouse.sqlite") as conn:
        assert conn.execute("SELECT COUNT(*) FROM wine").fetchone()[0] == 2


def test_extra_column_rejected(tmp_path):
    import pytest

    folder = tmp_path / "input"
    folder.mkdir()
    (folder / "wine_20261221.csv").write_text(
        "sample_id,alcohol,malic_acid,total_phenols\na1,12,1,2,extra\n"
    )
    with pytest.raises(ValueError, match="Лишние поля"):
        extract("20261221", str(tmp_path))
