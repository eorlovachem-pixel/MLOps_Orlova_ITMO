#!/usr/bin/env bash
set -euo pipefail
: "${API_KEY:?Перед запуском установи переменную API_KEY}"
uv run --extra export python -m wine_mlops.core train --onnx artifacts/wine.onnx
docker build -f docker/Dockerfile.serve -t itmo-wine-serve:base .
docker build -f docker/Dockerfile.model -t itmo-wine-serve:v1 .
kind get clusters | grep -qx wine-itmo || kind create cluster --name wine-itmo
kind load docker-image itmo-wine-serve:base itmo-wine-serve:v1 --name wine-itmo
kubectl --context kind-wine-itmo apply -f k8s/namespace.yaml
kubectl --context kind-wine-itmo -n wine-itmo create secret generic wine-api-secret \
  --from-literal=key="$API_KEY" --dry-run=client -o yaml | kubectl --context kind-wine-itmo apply -f -
kubectl --context kind-wine-itmo apply -k k8s
kubectl --context kind-wine-itmo -n wine-itmo rollout status deployment/wine-api --timeout=180s
kubectl --context kind-wine-itmo -n wine-itmo get deployments,pods,pvc,quota
