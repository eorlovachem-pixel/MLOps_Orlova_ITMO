"""API инференса. Никаких зависимостей от torch в контейнере сервиса."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI(title="ITMO Wine ML API", version="0.1.0")


class Features(BaseModel):
    features: list[list[float]]


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort

    path = os.getenv("MODEL_PATH", "/models/wine.onnx")
    if not Path(path).is_file():
        raise FileNotFoundError(f"Не найдена модель: {path}")
    try:
        return ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    except Exception as exc:
        # ONNX Runtime использует разные классы ошибок для повреждённых графов и файлов.
        raise OSError("Не удалось загрузить модель ONNX") from exc


def check_features(rows):
    max_batch = int(os.getenv("MAX_BATCH", "64"))
    if max_batch < 1:
        raise ValueError("MAX_BATCH должен быть положительным числом")
    if not rows or len(rows) > max_batch:
        raise ValueError(f"Ожидаю от 1 до {max_batch} объектов")
    if any(len(row) != 13 for row in rows):
        raise ValueError("У каждого объекта должно быть ровно 13 признаков")
    x = np.asarray(rows, dtype="float32")
    if not np.isfinite(x).all():
        raise ValueError("Признаки должны быть конечными числами")
    return x


@app.get("/health")
def health():
    return {"status": "ok", "version": os.getenv("MODEL_VERSION", "local")}


@app.get("/ready")
def ready():
    try:
        session()
    except (OSError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"ready": True}


@app.post("/predict")
def predict(payload: Features, x_api_key: str | None = Header(default=None)):
    import hmac

    key = os.getenv("API_KEY", "")
    if key and not hmac.compare_digest(key, x_api_key or ""):
        raise HTTPException(401, "Неверный ключ API")
    try:
        x = check_features(payload.features)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        logits = session().run(["logits"], {"features": x})[0]
    except (OSError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc
    return {
        "classes": np.argmax(logits, axis=1).tolist(),
        "version": os.getenv("MODEL_VERSION", "local"),
    }
