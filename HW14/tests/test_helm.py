from pathlib import Path

import yaml


def test_chart_and_values():
    base = Path("helm/wine-api")
    chart = yaml.safe_load((base / "Chart.yaml").read_text())
    values = yaml.safe_load((base / "values.yaml").read_text())
    assert chart["apiVersion"] == "v2" and values["replicaCount"] >= 1
    assert "{{ .Release.Name }}" in (base / "templates/deployment.yaml").read_text()
    assert "checksum/config" in (base / "templates/deployment.yaml").read_text()
    assert "/ready" in (base / "templates/tests/test-ready.yaml").read_text()
