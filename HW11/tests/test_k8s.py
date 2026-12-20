from pathlib import Path

import yaml


def test_deployment_and_service():
    d = yaml.safe_load(Path("k8s/deployment.yaml").read_text())
    s = yaml.safe_load(Path("k8s/service.yaml").read_text())
    assert d["spec"]["replicas"] == 2
    c = d["spec"]["template"]["spec"]["containers"][0]
    assert c["readinessProbe"]["httpGet"]["path"] == "/ready"
    assert c["livenessProbe"]["httpGet"]["path"] == "/health"
    assert s["spec"]["selector"] == d["spec"]["selector"]["matchLabels"]
