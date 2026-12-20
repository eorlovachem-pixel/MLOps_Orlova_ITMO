# ДЗ №14. Управление развёртыванием с Helm

Я сделала Helm chart для API. Вынесла число реплик, образы и настройки в отдельные файлы. Так могу менять параметры для разных окружений, не копируя все YAML-манифесты.

## Как я устроила Helm chart

В тестовом окружении мне может хватить одной реплики, а в другом понадобятся две. Также могут отличаться теги образов и размер PVC. Поэтому общую структуру держу в шаблонах Helm, а значения меняю через файлы `values`.

```text
HW14/helm/wine-api/
├── Chart.yaml
├── values.yaml
├── values-stage.yaml
├── values-production.yaml
└── templates/
    ├── configmap.yaml
    ├── deployment.yaml
    ├── pvc.yaml
    ├── service.yaml
    └── tests/test-ready.yaml
```

В `values.yaml` указала две реплики, образ API `itmo-wine-serve:base`, образ с моделью `itmo-wine-serve:v1`, размер PVC `128Mi`, имя Secret и ограничения ресурсов. Файлы `values-stage.yaml` и `values-production.yaml` позволяют подставлять разные параметры при генерации ресурсов. Я не храню ключ API в этих файлах.

## Как работает шаблон

```mermaid
flowchart LR
    A["values.yaml"] --> D["Helm templates"]
    B["values-stage.yaml"] --> D
    C["Chart.yaml"] --> D
    D --> E["Манифесты Kubernetes"]
    E --> F["Установка или обновление релиза"]
```

В шаблоне Deployment задала `replicaCount`, теги образов и запросы ресурсов через выражения Helm. Также использую аннотацию `checksum/config`: она зависит от содержимого шаблона ConfigMap. Когда конфигурация изменяется, меняется аннотация пода, и Deployment получает основание обновить экземпляры сервиса.

InitContainer копирует ONNX-модель в PVC. Основной контейнер читает этот том без права записи. Secret я создаю до установки релиза. Тестовый Pod из `tests/test-ready.yaml` обращается к `/ready` и проверяет, что API загрузил модель. В stage я ограничила размер запроса 16 объектами, в production — 64.

## Как я проверяю и устанавливаю chart

```bash
cd HW14
uv sync --group dev --extra serve
uv run --extra serve pytest -q

# Проверяю шаблоны без установки ресурсов
helm lint helm/wine-api
helm template wine helm/wine-api -f helm/wine-api/values-stage.yaml
helm template wine helm/wine-api -f helm/wine-api/values-production.yaml
```

Для локального запуска использую кластер kind из ДЗ №12. Выбираю отдельное пространство имён `wine-helm`, поскольку в `wine-itmo` квота допускает только один PVC. Сначала собираю образы из папки HW14 и загружаю их в кластер.

```bash
uv run --extra export python -m wine_mlops.core train --onnx artifacts/wine.onnx
docker build -f docker/Dockerfile.serve -t itmo-wine-serve:base .
docker build -f docker/Dockerfile.model -t itmo-wine-serve:v1 .
kind load docker-image itmo-wine-serve:base itmo-wine-serve:v1 --name wine-itmo
export HELM_KUBECONTEXT=kind-wine-itmo
kubectl --context kind-wine-itmo create namespace wine-helm --dry-run=client -o yaml | kubectl --context kind-wine-itmo apply -f -
export API_KEY="$(python -c 'import secrets; print(secrets.token_hex(24))')"
kubectl --context kind-wine-itmo -n wine-helm create secret generic wine-api-secret --from-literal=key="$API_KEY" --dry-run=client -o yaml | kubectl --context kind-wine-itmo apply -f -
helm upgrade --install wine helm/wine-api -n wine-helm --wait
helm test wine -n wine-helm
helm history wine -n wine-helm
```

Для отката к первой ревизии существует команда `helm rollback wine 1 -n wine-helm`, но она имеет смысл только после появления соответствующей истории релиза. Ревизия Helm и версия самой ONNX-модели являются разными понятиями: один релиз может менять настройки, не изменяя веса модели.

## Обновление модели

Если в PVC уже есть непустой файл `wine.onnx`, initContainer оставляет его на месте. Для смены весов нужно отдельно обновить файл и перезапустить поды или создать новый релиз с отдельным томом. При откате Helm содержимое PVC сохраняется.

## Источники

https://helm.sh/docs/chart_template_guide/

https://helm.sh/docs/helm/helm_upgrade/

https://helm.sh/docs/helm/helm_rollback/
