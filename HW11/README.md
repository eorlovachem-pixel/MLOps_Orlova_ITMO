# ДЗ №11. Развёртывание сервиса в Kubernetes

Я написала Kubernetes-манифесты для API. Настроила две реплики сервиса и управление обновлениями через Deployment.

## Как я устроила развёртывание

Использую ONNX-модель классификации вина и API на FastAPI. В предыдущих работах сервис запускался через Docker и Compose. Теперь отделяю описание контейнера от описания его размещения в кластере.

```mermaid
flowchart TB
    A["Клиент внутри кластера"] --> B["Service wine-api"]
    B --> C["Pod 1 с ONNX API"]
    B --> D["Pod 2 с ONNX API"]
    E["Deployment wine-api"] --> C
    E --> D
```

В `k8s/deployment.yaml` задала две реплики API, образ `itmo-wine-serve:v1` и лимиты ресурсов. Kubernetes должен поддерживать нужное число подов. Для доступа к ним создала `Service` типа ClusterIP. Он ищет поды с меткой `app: wine-api` и направляет запросы с порта 80 на 8000.

## Как я проверяю доступность и обновление

В Deployment использовала две проверки. `readinessProbe` обращается к `/ready` и определяет, можно ли передавать поду запросы. `livenessProbe` обращается к `/health` и позволяет Kubernetes обнаружить неработающий процесс. Для ML-сервиса это различие особенно важно: сервер может отвечать, но ещё не иметь доступной модели.

Стратегия `RollingUpdate` задана с `maxUnavailable: 0` и `maxSurge: 1`. При наличии достаточных ресурсов Kubernetes может сначала поднять дополнительную реплику, прежде чем убирать старую. При этом фактическая доступность зависит и от успешного прохождения readiness probe, ресурсов кластера и корректного образа.

Я установила запрос ресурсов 100m CPU и 128Mi памяти, а также пределы 500m CPU и 512Mi памяти. Эти значения помогают Kubernetes планировать ресурсы. Но их недостаточно, чтобы подтвердить работу под нагрузкой.

## Подготовка локального кластера

В `scripts/kind.sh` описала последовательность: обучение и экспорт ONNX, сборка базового образа сервиса, сборка образа с моделью, создание или использование кластера kind, загрузка образа внутрь кластера и применение манифестов.

```text
HW11/
├── k8s/
│   ├── deployment.yaml
│   ├── service.yaml
│   └── kustomization.yaml
├── scripts/kind.sh
├── docker/
└── src/wine_mlops/
```

```bash
cd HW11
uv sync --extra export --group dev --extra serve
uv run --extra serve pytest -q

# Нужны работающий Docker, kind и kubectl
bash scripts/kind.sh
kubectl --context kind-wine-itmo get pods,services
kubectl --context kind-wine-itmo rollout status deployment/wine-api
```

После успешного развёртывания ожидаю две доступные реплики и сервис `wine-api`. Для обновления сначала необходимо собрать и загрузить новый образ с отдельным тегом. После этого могу изменить образ Deployment, просмотреть историю и при необходимости выполнить откат:

```bash
kubectl --context kind-wine-itmo rollout history deployment/wine-api
kubectl --context kind-wine-itmo rollout undo deployment/wine-api
```

Не запускаю откат без подготовленного предыдущего состояния. Команда не восстанавливает произвольную версию модели, которой никогда не было в кластере.

## Проверка обновления

В тестах я проверяю поля манифестов. В кластере дополнительно смотрю на число готовых реплик и проверяю ответ `/ready` после обновления.

## Вывод

Я описала запуск API через Deployment и Service. Разобралась, как работают реплики и обновление. В HW12 отдельно настраиваю секреты, параметры и хранилище модели.

## Источники

https://kubernetes.io/docs/concepts/workloads/controllers/deployment/

https://kubernetes.io/docs/concepts/services-networking/service/

https://kind.sigs.k8s.io/
