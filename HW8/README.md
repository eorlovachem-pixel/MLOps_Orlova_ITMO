# ДЗ №8. Контейнеризация ML-сервиса с Docker

Я создала два Docker-образа. В первом обучаю модель, во втором отвечаю на запросы к API. Так мне не нужно устанавливать PyTorch в контейнер сервиса.

## Зачем я разделила контейнеры

В основе лежит классификация Wine по 13 химическим признакам. Обучение использует PyTorch, а для инференса я экспортирую модель в ONNX. Благодаря этому сервису нужны ONNX Runtime и FastAPI, но не нужен сам PyTorch.

```mermaid
flowchart LR
    A["Контейнер обучения: PyTorch"] --> B["Том с model.pt и wine.onnx"]
    B --> C["Контейнер сервиса: ONNX Runtime"]
    C --> D["HTTP API"]
```

В `Dockerfile.train` я устанавливаю библиотеки обучения и экспорта. Команда `wine_mlops.core train` сохраняет модель в `/models`. В `Dockerfile.serve` оставляю FastAPI, Uvicorn, NumPy и ONNX Runtime. Сервис запускаю от непривилегированного пользователя на порту 8000. В `Dockerfile.model` предусмотрела отдельный образ с готовой ONNX-моделью.

## Как я проверяю API

В `src/wine_mlops/serve.py` описала три конечные точки:

| Путь | Что проверяю или получаю |
|---|---|
| `GET /health` | Процесс отвечает и сообщает версию из окружения |
| `GET /ready` | ONNX-модель существует и может быть загружена |
| `POST /predict` | Модель возвращает классы по набору признаков |

Для одного запроса разрешено от 1 до 64 объектов. У каждого объекта должно быть ровно 13 конечных чисел. Некорректная форма даёт HTTP 422. Если `API_KEY` задан и не пуст, передаю его в заголовке `X-API-Key`. Без заголовка или с неверным ключом получаю HTTP 401. По умолчанию проверка ключа отключена. Модель загружаю через кешируемую функцию `session`, чтобы не читать файл при каждом запросе.

Эти проверки не равны. `/health` показывает, что сервер отвечает. `/ready` проверяет ещё и загрузку модели. Если `/health` работает, но `/ready` вернул 503, сначала проверяю файл ONNX.

## Структура проекта

```text
HW8/
├── docker/
│   ├── Dockerfile.train
│   ├── Dockerfile.serve
│   └── Dockerfile.model
├── src/wine_mlops/
│   ├── core.py
│   └── serve.py
├── tests/
└── pyproject.toml
```

## Сборка и запуск

```bash
cd HW8
uv sync --group dev --extra serve
uv run --extra serve pytest -q

# Собираю отдельные образы
docker build -f docker/Dockerfile.train -t wine-train:hw8 .
docker build -f docker/Dockerfile.serve -t wine-serve:hw8 .
docker volume create wine-model

# Обучение сохраняет модель в том
docker run --rm -v wine-model:/models wine-train:hw8

# Сервис получает тот же том только для чтения
docker run --rm -p 127.0.0.1:8000:8000 -v wine-model:/models:ro wine-serve:hw8
```

В другом терминале после запуска сервиса проверяю доступность и предсказание:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
curl -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"features":[[14.23,1.71,2.43,15.6,127,2.8,3.06,0.28,2.29,5.64,1.04,3.92,1065]]}'
```

В ответе `/predict` получаю список классов `classes` и версию модели `version`.

## Что проверила и ограничения

Через TestClient проверила запрос к API с моделью из ДЗ №7. Для приведённого примера получила класс 0. При повреждённом файле модели `/health` возвращает HTTP 200, а `/ready` — HTTP 503.

## Вывод

Я отделила обучение от API и передаю модель через том Docker. Теперь сервис можно обновлять без установки библиотек обучения в его образ.

## Источники

https://docs.docker.com/build/

https://fastapi.tiangolo.com/

https://onnxruntime.ai/docs/
