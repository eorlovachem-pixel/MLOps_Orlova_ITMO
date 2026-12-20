"""Небольшой идемпотентный ETL химических измерений вин для Airflow."""

import csv
import json
import math
import sqlite3
from pathlib import Path

FIELDS = ["sample_id", "alcohol", "malic_acid", "total_phenols"]


def extract(day: str, root: str = "storage") -> str:
    home = Path(root)
    source = home / "input" / f"wine_{day}.csv"
    if not source.is_file():
        raise FileNotFoundError(source)
    home.joinpath("staging").mkdir(parents=True, exist_ok=True)
    target = home / "staging" / f"wine_{day}.csv"
    with source.open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != FIELDS:
            raise ValueError("Неверные заголовки CSV")
        rows = list(rd)
        if any(None in row for row in rows):
            raise ValueError("Лишние поля в строке CSV")
    with target.open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        wr.writerows(rows)
    return str(target)


def transform(day: str, root: str = "storage") -> dict:
    home = Path(root)
    path = home / "staging" / f"wine_{day}.csv"
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    clean = []
    seen = set()
    for row in rows:
        try:
            id_ = row["sample_id"].strip()
            x = [float(row[k]) for k in FIELDS[1:]]
            if not id_ or id_ in seen or any(not math.isfinite(v) or v < 0 for v in x):
                continue
        except (ValueError, TypeError, KeyError):
            continue
        seen.add(id_)
        clean.append(dict(zip(FIELDS, [id_, *x])))
    if not clean:
        raise ValueError("Нет корректных измерений")
    dest = home / "processed"
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"wine_{day}.csv"
    with target.open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        wr.writerows(clean)
    summary = {
        "day": day,
        "read": len(rows),
        "valid": len(clean),
        "removed": len(rows) - len(clean),
    }
    (dest / f"{day}_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def load(day: str, root: str = "storage") -> dict:
    home = Path(root)
    file = home / "processed" / f"wine_{day}.csv"
    with file.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    db = home / "warehouse.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS wine (day TEXT NOT NULL, sample_id TEXT NOT NULL, "
            "alcohol REAL NOT NULL, malic_acid REAL NOT NULL, total_phenols REAL NOT NULL, "
            "PRIMARY KEY (day,sample_id))"
        )
        conn.execute("DELETE FROM wine WHERE day=?", (day,))
        conn.executemany(
            "INSERT INTO wine VALUES (?,?,?,?,?)",
            [
                (
                    day,
                    r["sample_id"],
                    float(r["alcohol"]),
                    float(r["malic_acid"]),
                    float(r["total_phenols"]),
                )
                for r in rows
            ],
        )
    return {"day": day, "loaded": len(rows), "db": str(db)}


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("day")
    p.add_argument("--root", default="storage")
    args = p.parse_args()
    extract(args.day, args.root)
    print(transform(args.day, args.root))
    print(load(args.day, args.root))
