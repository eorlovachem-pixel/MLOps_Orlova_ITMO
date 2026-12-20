from pathlib import Path

from wine_mlops.profile import measure
from wine_mlops.stages import prepare, train


def test_data_and_train(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert prepare() == 178
    Path("params.yaml").write_text(
        "data:\n  seed: 42\ntrain:\n  epochs: 1\n  lr: 0.01\n  hidden: 8\n"
    )
    result = train()
    assert result["epochs"] == 1 and Path("artifacts/model.pt").exists()


def test_profiler(tmp_path):
    r = measure(1, str(tmp_path / "prof.json"))
    assert r["operators"] > 0
