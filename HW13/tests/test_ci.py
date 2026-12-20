from pathlib import Path

import yaml


def test_gitlab_pipeline():
    data = yaml.safe_load(Path(".gitlab-ci.yml").read_text())
    assert data["stages"] == ["lint", "test", "build"]
    assert data["build"]["stage"] == "build"


def test_github_pipeline():
    source = Path("../.github/workflows/hw5-hw15.yml")
    if not source.exists():
        # В изолированной папке HW13 локальный тест не зависит от корня репозитория.
        return
    workflow = yaml.safe_load(source.read_text())
    assert "jobs" in workflow
