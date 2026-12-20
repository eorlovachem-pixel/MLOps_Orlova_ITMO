from pathlib import Path

import yaml


def test_compose_success_order():
    c = yaml.safe_load(Path("compose.yaml").read_text())
    assert {"train", "serve"} <= set(c["services"])
    serve = c["services"]["serve"]
    assert serve["depends_on"]["train"]["condition"] == "service_completed_successfully"
    assert any(":ro" in v for v in serve["volumes"])
    assert c["services"]["train"]["volumes"] == ["model:/models"]
