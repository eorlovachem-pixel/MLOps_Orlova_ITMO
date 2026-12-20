import argparse
import csv
import json
from pathlib import Path

import yaml
from sklearn.datasets import load_wine

from wine_mlops.core import fit


def prepare(output="data/wine.csv"):
    ds = load_wine()
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow([f"f{i}" for i in range(13)] + ["target"])
        for features, target in zip(ds.data, ds.target):
            wr.writerow(list(features) + [int(target)])
    return len(ds.target)


def train(parameters="params.yaml"):
    p = yaml.safe_load(Path(parameters).read_text(encoding="utf-8"))
    return fit(
        epochs=int(p["train"]["epochs"]),
        lr=float(p["train"]["lr"]),
        hidden=int(p["train"]["hidden"]),
        seed=int(p["data"]["seed"]),
        dataset_path="data/wine.csv",
        output="artifacts/model.pt",
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["prepare", "train"])
    a = p.parse_args()
    print(json.dumps({"result": prepare() if a.stage == "prepare" else train()}, indent=2))


if __name__ == "__main__":
    main()
