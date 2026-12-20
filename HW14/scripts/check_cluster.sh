#!/usr/bin/env bash
set -euo pipefail

build_images() {
  local hw=$1
  docker build -f "$hw/docker/Dockerfile.serve" -t itmo-wine-serve:base "$hw"
  docker build -f "$hw/docker/Dockerfile.model" -t itmo-wine-serve:v1 "$hw"
  kind load docker-image itmo-wine-serve:base itmo-wine-serve:v1 --name wine-itmo
}

probe() {
  local ns=$1 service=$2 key=$3 count=$4 expected=$5 port=18000 pid
  kubectl -n "$ns" port-forward "svc/$service" "$port:80" >/tmp/wine-port-forward.log 2>&1 &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' RETURN
  for attempt in {1..30}; do
    if curl -fsS "http://127.0.0.1:$port/ready"; then break; fi
    sleep 1
  done
  python - "$port" "$key" "$count" "$expected" <<'PY'
import json
import sys
import urllib.request
import urllib.error
port, key, count, expected = sys.argv[1:]
url = f"http://127.0.0.1:{port}/predict"
body = json.dumps({"features": [[14.23,1.71,2.43,15.6,127,2.8,3.06,0.28,2.29,5.64,1.04,3.92,1065]] * int(count)}).encode()

def request(token):
    headers = {"Content-Type": "application/json"}
    if token: headers["X-API-Key"] = token
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=15) as result:
            return result.status, json.load(result)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)

if key:
    assert request("")[0] == 401
status, response = request(key)
assert status == int(expected), (status, response)
if status == 200:
    assert len(response["classes"]) == int(count)
    assert all(c in (0, 1, 2) for c in response["classes"])
print(f"HTTP {status}, batch={count}")
PY
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  trap - RETURN
}

build_images HW11
kubectl apply -k HW11/k8s
kubectl rollout status deployment/wine-api --timeout=240s
probe default wine-api "" 1 200

build_images HW12
key=$(python -c 'import secrets; print(secrets.token_hex(24))')
kubectl apply -f HW12/k8s/namespace.yaml
kubectl -n wine-itmo create secret generic wine-api-secret --from-literal=key="$key"
kubectl apply -k HW12/k8s
kubectl -n wine-itmo rollout status deployment/wine-api --timeout=240s
kubectl -n wine-itmo get pvc wine-model -o jsonpath='{.status.phase}' | grep -q Bound
probe wine-itmo wine-api "$key" 1 200
kubectl -n wine-itmo rollout restart deployment/wine-api
kubectl -n wine-itmo rollout status deployment/wine-api --timeout=240s
probe wine-itmo wine-api "$key" 65 422

build_images HW14
kubectl create namespace wine-helm
kubectl -n wine-helm create secret generic wine-api-secret --from-literal=key="$key"
helm upgrade --install wine HW14/helm/wine-api -n wine-helm -f HW14/helm/wine-api/values-stage.yaml --wait --timeout 4m
helm test wine -n wine-helm --timeout 2m
probe wine-helm wine-api "$key" 17 422
helm upgrade wine HW14/helm/wine-api -n wine-helm -f HW14/helm/wine-api/values-production.yaml --wait --timeout 4m
probe wine-helm wine-api "$key" 17 200
helm rollback wine 1 -n wine-helm --wait --timeout 4m
probe wine-helm wine-api "$key" 17 422
helm history wine -n wine-helm
