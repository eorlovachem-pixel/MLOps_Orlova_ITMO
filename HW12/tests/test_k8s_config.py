from pathlib import Path

import yaml


def test_config_and_secret_reference():
    m = yaml.safe_load(Path("k8s/configmap.yaml").read_text())
    d = yaml.safe_load(Path("k8s/deployment.yaml").read_text())
    container = d["spec"]["template"]["spec"]["containers"][0]
    assert m["data"]["MODEL_PATH"] == "/models/wine.onnx"
    assert container["env"][0]["valueFrom"]["secretKeyRef"]["name"] == "wine-api-secret"
    assert container["volumeMounts"][0]["readOnly"] is True
    assert d["spec"]["template"]["spec"]["initContainers"][0]["name"] == "copy-model"
    quota = yaml.safe_load(Path("k8s/quota.yaml").read_text())
    assert int(quota["spec"]["hard"]["pods"]) >= 2
