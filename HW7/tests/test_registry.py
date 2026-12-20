import pytest

from wine_mlops.registry import assign_alias


class FakeClient:
    def __init__(self):
        self.current = {}

    def set_registered_model_alias(self, name, alias, version):
        self.current[name, alias] = version

    def get_model_version_by_alias(self, name, alias):
        from types import SimpleNamespace

        return SimpleNamespace(version=self.current[name, alias])


def test_aliases():
    cli = FakeClient()
    assert assign_alias(cli, "wine", "champion", 2) == "2"
    with pytest.raises(ValueError):
        assign_alias(cli, "wine", "Production", 1)


def test_onnx_parity_when_dependencies_available(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    from wine_mlops.core import export, fit

    path = str(tmp_path / "model.pt")
    fit(epochs=2, output=path)
    info = export(path, str(tmp_path / "wine.onnx"))
    assert info["max_abs_error"] < 1e-4
