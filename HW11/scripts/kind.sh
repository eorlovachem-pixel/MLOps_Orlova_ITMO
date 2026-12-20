#!/usr/bin/env bash
set -euo pipefail
# Сначала соберу локальную ONNX модель. Для экспорта нужен uv sync --extra export.
uv run --extra export python -m wine_mlops.core train --epochs 8 --onnx artifacts/wine.onnx
# Сначала собираю базовый serving образ, затем добавляю модель в версионированный.
docker build -f docker/Dockerfile.serve -t itmo-wine-serve:base .
docker build -f docker/Dockerfile.model -t itmo-wine-serve:v1 .
kind get clusters | grep -qx wine-itmo || kind create cluster --name wine-itmo
kind load docker-image itmo-wine-serve:v1 --name wine-itmo
kubectl --context kind-wine-itmo apply -k k8s
kubectl --context kind-wine-itmo rollout status deployment/wine-api --timeout=180s
kubectl --context kind-wine-itmo get pods,service
