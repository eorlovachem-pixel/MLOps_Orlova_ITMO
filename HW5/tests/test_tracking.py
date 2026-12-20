def test_experiment_selection(monkeypatch, tmp_path):
    from wine_mlops import experiments

    saved = []
    monkeypatch.setattr(
        experiments,
        "run",
        lambda uri, lr, hidden, epochs: (
            saved.append((lr, hidden)) or {"accuracy": lr, "hidden": hidden}
        ),
    )
    monkeypatch.chdir(tmp_path)
    ranked = experiments.compare("sqlite:///test.db")
    assert saved == [(0.01, 16), (0.01, 32), (0.003, 32)]
    assert [item["accuracy"] for item in ranked] == [0.01, 0.01, 0.003]
