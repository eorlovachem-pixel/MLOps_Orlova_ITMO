import numpy as np
import pytest

from wine_mlops.serve import check_features


def test_valid_features():
    result = check_features([[0.5] * 13, [0.25] * 13])
    assert result.shape == (2, 13)


def test_invalid_features():
    for rows in [[], [[1] * 12], [[float("nan")] * 13], [[0.0] * 13] * 65]:
        with pytest.raises(ValueError):
            check_features(rows)


def test_api_health():
    from fastapi.testclient import TestClient

    from wine_mlops.serve import app

    assert TestClient(app).get("/health").status_code == 200


def test_api_mock_inference(monkeypatch):
    from fastapi.testclient import TestClient

    import wine_mlops.serve as api

    class Session:
        def run(self, outputs, inputs):
            rows = inputs["features"].shape[0]
            return [np.tile(np.array([[0, 1, 0]], dtype="float32"), (rows, 1))]

    monkeypatch.setattr(api, "session", lambda: Session())
    monkeypatch.setenv("API_KEY", "abc")
    client = TestClient(api.app)
    assert client.post("/predict", json={"features": [[1] * 13]}).status_code == 401
    resp = client.post("/predict", headers={"x-api-key": "abc"}, json={"features": [[1] * 13]})
    assert resp.status_code == 200 and resp.json()["classes"] == [1]


def test_corrupt_model_is_not_ready(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from wine_mlops.serve import app, session

    model = tmp_path / "broken.onnx"
    model.write_bytes(b"invalid model")
    monkeypatch.setenv("MODEL_PATH", str(model))
    session.cache_clear()
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503
