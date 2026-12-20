"""Сохраняю воспроизводимые запуски в MLflow Tracking."""

import argparse
import json
from pathlib import Path

from wine_mlops.core import fit


def run(tracking_uri: str, lr: float, hidden: int, epochs: int, seed: int = 42):
    import mlflow

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("itmo-wine-hw5")
    with mlflow.start_run() as run:
        mlflow.log_params({"learning_rate": lr, "hidden": hidden, "epochs": epochs, "seed": seed})
        metrics = fit(
            lr=lr,
            hidden=hidden,
            epochs=epochs,
            seed=seed,
            output=f"artifacts/{run.info.run_id}/model.pt",
        )
        mlflow.log_metrics({"test_accuracy": metrics["accuracy"], "final_loss": metrics["loss"]})
        mlflow.log_artifact(metrics["model_path"], artifact_path="model")
        mlflow.log_artifact(
            str(Path(metrics["model_path"]).parent / "metrics.json"), artifact_path="metrics"
        )
        mlflow.set_tag("dataset", "sklearn:load_wine")
        return {"run_id": run.info.run_id, **metrics}


def compare(tracking_uri: str):
    result = []
    for lr, hidden in [(0.01, 16), (0.01, 32), (0.003, 32)]:
        result.append(run(tracking_uri, lr, hidden, epochs=10))
    Path("reports").mkdir(exist_ok=True)
    Path("reports/comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    return sorted(result, key=lambda x: x["accuracy"], reverse=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tracking-uri", default="sqlite:///mlflow.db")
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--hidden", type=int, default=24)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--compare", action="store_true")
    args = p.parse_args()
    result = (
        compare(args.tracking_uri)
        if args.compare
        else run(args.tracking_uri, args.lr, args.hidden, args.epochs)
    )
    print(json.dumps(result, indent=2))
