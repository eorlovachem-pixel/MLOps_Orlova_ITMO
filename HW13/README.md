# ДЗ №13. Автоматизация проверок и сборки

Я настроила конфигурации проверок для GitLab CI и GitHub Actions. Теперь одни и те же команды можно запускать после каждого изменения кода. Это помогает раньше замечать ошибки.

## Зачем я добавила CI

Даже маленькая правка может сломать загрузку данных или API. Поэтому сначала запускаю анализ кода, затем тесты и сборку образа. При ошибке анализирую журнал соответствующего этапа.

В папке `HW13` создала `.gitlab-ci.yml` с тремя стадиями:

```mermaid
flowchart LR
    A["Изменение кода"] --> B["lint"]
    B --> C["test"]
    C --> D["build"]
    D --> E["Отчёт о выполнении"]
```

Стадия `lint` запускает Ruff для исходников и тестов. `test` устанавливает зависимости сервиса и выполняет проверку API и CI-конфигурации. `build` использует Docker in Docker для сборки образа инференса. В GitLab для такого задания нужен Runner с подходящими правами и настройками Docker.

## GitHub Actions в основном репозитории

Для проекта используется корневая конфигурация `.github/workflows/hw5-hw15.yml`. Она запускает тесты в HW1, HW2, HW4 и HW5–HW15. В HW3 я отдельно запускаю pytest и DVC локально. Задание Docker проверяет конфигурации Compose и сборку образа сервиса. Задание Helm проверяет корректность шаблонов.

## Структура

```text
HW13/
├── .gitlab-ci.yml
├── docker/
├── k8s/
├── src/wine_mlops/
└── tests/
    ├── test_ci.py
    ├── test_core.py
    └── test_serve.py
```

В `tests/test_ci.py` я читаю GitLab YAML и проверяю, что в нём перечислены стадии `lint`, `test`, `build`. Если корневой GitHub workflow доступен, тест дополнительно проверяет наличие секции `jobs`. Это именно проверка структуры конфигурации, а не замена настоящему Runner.

## Локальные проверки

```bash
cd HW13
uv python install 3.12
uv sync --group dev --extra serve
uv run --extra serve pytest -q
uv run ruff check src tests
uv run ruff format --check src tests

# Отдельно проверяю контейнер в окружении с Docker
docker build -f docker/Dockerfile.serve -t wine-api:ci .
```

При ошибке открываю журнал конкретного шага в GitHub Actions. Если тесты прошли, а образ не собрался, проверяю путь к Dockerfile и доступность Docker на Runner.

## Источники

https://docs.gitlab.com/ci/

https://docs.github.com/actions

https://docs.astral.sh/ruff/
