"""Управление зарегистрированными моделями и алиасами MLflow."""

import argparse
import json

from wine_mlops.core import export, fit

MODEL_NAME = "itmo_wine_classifier"


def assign_alias(client, name, alias, version):
    if alias not in {"champion", "challenger"}:
        raise ValueError("Ожидаю champion или challenger")
    client.set_registered_model_alias(name, alias, str(version))
    return client.get_model_version_by_alias(name, alias).version


def register(tracking_uri="sqlite:///mlflow.db", alias="challenger"):
    import mlflow
    from mlflow import MlflowClient

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("itmo-wine-hw7")
    with mlflow.start_run():
        result = fit(epochs=12)
        onnx_info = export(result["model_path"])
        mlflow.log_params({k: result[k] for k in ("epochs", "lr", "hidden", "seed")})
        mlflow.log_metric("accuracy", result["accuracy"])
        # Использую pyfunc-обёртку ONNX, чтобы версия была загружаема по models:/ URI.
        import onnxruntime as ort

        class WineONNX(mlflow.pyfunc.PythonModel):
            def load_context(self, context):
                self.session = ort.InferenceSession(
                    context.artifacts["onnx"], providers=["CPUExecutionProvider"]
                )

            def predict(self, context, model_input, params=None):
                import numpy as np

                data = np.asarray(model_input, dtype="float32")
                logits = self.session.run(["logits"], {"features": data})[0]
                return np.argmax(logits, axis=1)

        info = mlflow.pyfunc.log_model(
            name="wine_model",
            python_model=WineONNX(),
            artifacts={"onnx": onnx_info["onnx_path"]},
            registered_model_name=MODEL_NAME,
            pip_requirements=["mlflow", "onnxruntime", "numpy"],
        )
        client = MlflowClient()
        version = assign_alias(client, MODEL_NAME, alias, info.registered_model_version)
        return {"version": version, "alias": alias, "uri": info.model_uri, **onnx_info}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--uri", default="sqlite:///mlflow.db")
    p.add_argument("--alias", default="challenger", choices=["champion", "challenger"])
    a = p.parse_args()
    print(json.dumps(register(a.uri, a.alias), indent=2))
