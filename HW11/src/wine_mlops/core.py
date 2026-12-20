"""Воспроизводимая классификация вин по 13 химическим признакам."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from sklearn.datasets import load_wine
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

N_FEATURES = 13
N_CLASSES = 3


def data(seed: int = 42, source_csv: str | None = None):
    if source_csv is None:
        ds = load_wine()
        samples, labels = ds.data.astype("float32"), ds.target.astype("int64")
    else:
        raw = np.loadtxt(source_csv, delimiter=",", skiprows=1, dtype="float32")
        if raw.ndim != 2 or raw.shape[1] != 14:
            raise ValueError("Ожидаю CSV с 13 признаками и меткой")
        samples, labels = raw[:, :13], raw[:, 13].astype("int64")
    x_train, x_test, y_train, y_test = train_test_split(
        samples,
        labels,
        test_size=0.25,
        stratify=labels,
        random_state=seed,
    )
    scaler = StandardScaler().fit(x_train)  # Не смотрю на тест при нормировке.
    return (
        scaler.transform(x_train).astype("float32"),
        scaler.transform(x_test).astype("float32"),
        y_train,
        y_test,
        scaler.mean_.astype("float32"),
        scaler.scale_.astype("float32"),
    )


def make_model(hidden: int = 24):
    if hidden < 2:
        raise ValueError("hidden должен быть >= 2")
    return torch.nn.Sequential(
        torch.nn.Linear(N_FEATURES, hidden), torch.nn.ReLU(), torch.nn.Linear(hidden, N_CLASSES)
    )


def fit(
    *,
    epochs: int = 8,
    lr: float = 0.01,
    hidden: int = 24,
    seed: int = 42,
    output: str = "artifacts/model.pt",
    dataset_path: str | None = None,
    device: str = "auto",
) -> dict:
    if epochs < 1 or lr <= 0:
        raise ValueError("Нужны положительные epochs и lr")
    torch.manual_seed(seed)
    x_train, x_test, y_train, y_test, mean, scale = data(seed, dataset_path)
    actual_device = (
        "cuda"
        if device == "auto" and torch.cuda.is_available()
        else ("cpu" if device == "auto" else device)
    )
    if actual_device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Запрошена CUDA, но torch.cuda.is_available() = False")
    model = make_model(hidden).to(actual_device)
    optim = torch.optim.Adam(model.parameters(), lr=lr)
    xt = torch.from_numpy(x_train).to(actual_device)
    yt = torch.from_numpy(y_train).to(actual_device)
    losses = []
    model.train()
    for _ in range(epochs):
        optim.zero_grad()
        loss = torch.nn.functional.cross_entropy(model(xt), yt)
        loss.backward()
        optim.step()
        losses.append(float(loss.detach()))
    model.eval()
    with torch.inference_mode():
        pred = model(torch.from_numpy(x_test).to(actual_device)).argmax(dim=1).cpu().numpy()
    accuracy = float((pred == y_test).mean())
    p = Path(output)
    p.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "weights": {k: v.cpu() for k, v in model.state_dict().items()},
            "hidden": hidden,
            "mean": torch.as_tensor(mean.copy()),
            "scale": torch.as_tensor(scale.copy()),
            "seed": seed,
            "epochs": epochs,
        },
        p,
    )
    result = {
        "accuracy": accuracy,
        "loss": losses[-1],
        "epochs": epochs,
        "lr": lr,
        "hidden": hidden,
        "seed": seed,
        "device": actual_device,
        "model_path": str(p),
    }
    (p.parent / "metrics.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return result


def restore(path: str):
    bundle = torch.load(path, map_location="cpu", weights_only=True)
    model = make_model(int(bundle["hidden"]))
    model.load_state_dict(bundle["weights"])
    model.eval()
    return model, bundle


class WithScaling(torch.nn.Module):
    def __init__(self, model, mean, scale):
        super().__init__()
        self.model = model
        self.register_buffer("mean", torch.as_tensor(mean, dtype=torch.float32))
        self.register_buffer("scale", torch.as_tensor(scale, dtype=torch.float32))

    def forward(self, x):
        return self.model((x - self.mean) / self.scale)


def export(path: str = "artifacts/model.pt", output: str = "artifacts/wine.onnx") -> dict:
    """Экспортирую модель вместе с нормировкой и проверяю совпадение вывода."""
    import onnx  # требуется дополнительная группа export
    import onnxruntime as ort

    model, bundle = restore(path)
    wrapped = WithScaling(model, bundle["mean"], bundle["scale"])
    wrapped.eval()
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        wrapped,
        torch.randn(1, N_FEATURES),
        str(out),
        input_names=["features"],
        output_names=["logits"],
        dynamic_axes={"features": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17,
        dynamo=False,
    )
    onnx.checker.check_model(str(out))
    x = np.asarray(load_wine().data[:5], dtype="float32")
    with torch.inference_mode():
        expected = wrapped(torch.from_numpy(x)).numpy()
    session = ort.InferenceSession(str(out), providers=["CPUExecutionProvider"])
    actual = session.run(["logits"], {"features": x})[0]
    err = float(np.max(np.abs(expected - actual)))
    if not np.isfinite(err) or err > 1e-4:
        raise RuntimeError(f"ONNX/PyTorch parity error {err}")
    meta = {
        "model": "wine-mlp",
        "features": N_FEATURES,
        "classes": N_CLASSES,
        "max_abs_error": err,
        "onnx_path": str(out),
    }
    (out.parent / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main():
    parser = argparse.ArgumentParser(description="Обучение, оценка и экспорт Wine MLP")
    subs = parser.add_subparsers(dest="command", required=True)
    train = subs.add_parser("train")
    train.add_argument("--epochs", type=int, default=8)
    train.add_argument("--lr", type=float, default=0.01)
    train.add_argument("--hidden", type=int, default=24)
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--output", default="artifacts/model.pt")
    train.add_argument("--onnx", default=None)
    train.add_argument("--data", default=None)
    train.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    exp = subs.add_parser("export")
    exp.add_argument("--input", default="artifacts/model.pt")
    exp.add_argument("--output", default="artifacts/wine.onnx")
    args = parser.parse_args()
    if args.command == "train":
        result = fit(
            epochs=args.epochs,
            lr=args.lr,
            hidden=args.hidden,
            seed=args.seed,
            output=args.output,
            dataset_path=args.data,
            device=args.device,
        )
        if args.onnx:
            result["export"] = export(args.output, args.onnx)
    else:
        result = export(args.input, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
