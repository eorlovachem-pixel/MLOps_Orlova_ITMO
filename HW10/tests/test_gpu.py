from wine_mlops.gpu import diagnose


def test_gpu_info_schema():
    r = diagnose()
    assert isinstance(r["cuda_available"], bool)
    assert r["gpu_count"] >= 0


def test_explicit_cuda_does_not_fall_back(monkeypatch, tmp_path):
    import pytest
    import torch

    from wine_mlops.core import fit

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    with pytest.raises(RuntimeError, match="CUDA"):
        fit(device="cuda", output=str(tmp_path / "model.pt"))
    assert not (tmp_path / "model.pt").exists()
