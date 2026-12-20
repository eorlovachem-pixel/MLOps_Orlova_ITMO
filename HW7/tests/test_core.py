import pytest

from wine_mlops.core import data, fit, make_model, restore


def test_data_has_no_leakage():
    x_train, x_test, _y_train, _y_test, _mean, scale = data()
    assert x_train.shape[1] == x_test.shape[1] == 13
    assert len(x_train) + len(x_test) == 178
    assert abs(x_train.mean(axis=0)).max() < 0.01
    assert min(scale) > 0


def test_hidden():
    with pytest.raises(ValueError):
        make_model(1)


def test_train_and_restore(tmp_path):
    target = tmp_path / "model.pt"
    result = fit(epochs=2, output=str(target))
    _model, details = restore(str(target))
    assert 0 <= result["accuracy"] <= 1
    assert int(details["hidden"]) == 24
    assert (tmp_path / "metrics.json").exists()


def test_bad_hyperparameters(tmp_path):
    with pytest.raises(ValueError):
        fit(epochs=0, output=str(tmp_path / "model.pt"))
