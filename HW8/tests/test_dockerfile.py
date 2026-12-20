from pathlib import Path


def test_serving_does_not_depend_on_torch():
    s = Path("docker/Dockerfile.serve").read_text()
    assert "onnxruntime" in s and "torch>=" not in s
    assert "USER 10001" in s


def test_training_is_isolated():
    s = Path("docker/Dockerfile.train").read_text()
    assert "wine_mlops.core" in s
