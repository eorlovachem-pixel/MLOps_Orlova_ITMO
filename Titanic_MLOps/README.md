# Titanic Data Science Solutions — мой MLOps-проект

Я взяла за основу **[Titanic Data Science Solutions](https://www.kaggle.com/code/startupsci/titanic-data-science-solutions)** — учебный ноутбук Манавa Сехгала (Manav Sehgal, Startupsci). В оригинале автор анализирует данные Titanic, выделяет обращение `Title` из имени, восстанавливает пропуски возраста с учётом пола и класса, создаёт признак `Age × Pclass` и сравнивает девять моделей. В конце он выбирает Random Forest и формирует `submission.csv`.

Я сохранила эти идеи, но разделила исследовательский ноутбук и воспроизводимый код. Теперь обработка, сравнение моделей, обучение и предсказание находятся в обычном Python-пакете. Тесты не зависят от загрузки данных Kaggle. Система сборки, API, Docker, DVC и Airflow работают поверх одного и того же кода, но **не нужны для запуска базового примера**.

## Исходный ноутбук и авторство

- [Нотбук автора на Kaggle](https://www.kaggle.com/code/startupsci/titanic-data-science-solutions).
- [Открытый исходник автора на GitHub](https://github.com/Startupsci/data-science-notebooks/blob/master/titanic-data-science-solutions.ipynb).
- `notebooks/upstream_titanic-data-science-solutions.ipynb` — копия исходного ноутбука из GitHub Startupsci, для сравнения. Она написана для старой версии Python и не запускается без исправлений.
- `notebooks/titanic_adapted.ipynb` — моя адаптация для Python 3.12 и пакета `titanic_mlops`.
- `notebooks/UPSTREAM_LICENSE.txt` — MIT-лицензия репозитория Startupsci. На странице Kaggle отдельно указана Apache 2.0. Источники и условия распространения помечаю отдельно; своим кодом не заменяю авторство исходного ноутбука.

## Структура

```text
Titanic_MLOps/
├── notebooks/                 # исходный ноутбук и моя адаптация
├── src/titanic_mlops/        # Python-пакет: признаки, модели, CLI, HTTP API
├── tests/                   # pytest на небольших искусственных наборах
├── pyproject.toml            # система сборки и зависимости
├── params.yaml               # параметры Random Forest и holdout
├── dvc.yaml                  # граф validate → train → submit
├── airflow/                  # необязательный DAG и Docker Compose
├── Dockerfile, compose.yaml  # отдельный API-инференс
└── docs/ARCHITECTURE.md      # решения и границы проверки
```

## 1. Окружение и сборка

Работаю из папки `Titanic_MLOps`, используя Python 3.12, `uv` и `setuptools`:

```bash
uv python install 3.12
uv sync --group dev --extra api
uv run pytest -q
uv run ruff check .
uv build
```

`uv` управляет окружением, а `setuptools` собирает пакет как wheel. Дополнительный `uv.lock` создаю командой `uv lock` при доступе к индексу пакетов. Его не подменяю ручным списком версий. В контейнере использую заранее объявленные зависимости; для строгой воспроизводимости в дальнейшем закреплю lockfile и версии образов.

## 2. Данные Kaggle

Сначала принимаю правила [соревнования Titanic](https://www.kaggle.com/competitions/titanic/data). Затем кладу два CSV в `data/raw/`:

```text
data/raw/train.csv
data/raw/test.csv
```

Или скачиваю их через Kaggle CLI после настройки авторизации:

```bash
uvx kaggle competitions download -c titanic -p data/raw
python -m zipfile -e data/raw/titanic.zip data/raw
```

Настоящие CSV не добавляю в Git. В CI использую небольшие синтетические данные с той же схемой, поэтому тесты не требуют аккаунта Kaggle.

## 3. Анализ, обучение и сравнение моделей

```bash
uv run titanic-mlops validate-data
uv run titanic-mlops train
uv run titanic-mlops predict
```

На этапе `train` я сравниваю те же девять семейств классификаторов, что в работе автора: Logistic Regression, SVC, KNN, Gaussian NB, Perceptron, Linear SVC, SGD, Decision Tree и Random Forest. **Оцениваю их на общей отложенной выборке**, а не на тех же строках, на которых они обучались. Таблица результатов появляется в `reports/model_comparison.csv`.

Для итогового `submission.csv` я оставляю Random Forest с воспроизводимым `random_state`. После локальной проверки переобучаю его на всех доступных размеченных данных. Файлы результатов:

- `reports/schema.json` — проверка схемы;
- `reports/model_comparison.csv` — девять моделей и accuracy на holdout;
- `reports/validation.json` — accuracy Random Forest на holdout;
- `artifacts/model.joblib` — модель вместе с преобразованиями;
- `artifacts/submission.csv` — только столбцы `PassengerId`, `Survived`.

**Holdout accuracy не равна оценке Kaggle.** Без отправки `submission.csv` в конкурс я не указываю баллы leaderboard.

## 4. Почему предобработка внутри Pipeline

В исходном ноутбуке многие операции применяются непосредственно к таблицам. В своей версии я храню заполнение возраста, выделение `Title`, кодирование категорий и модель в `scikit-learn Pipeline`. Медианы для восстановления `Age` рассчитываю **только на тренировочной части** каждого эксперимента. Для тестовой части использую те же правила, а не новые статистики из неё. Это позволяет повторять обучение без утечки информации.

## 5. Отслеживание экспериментов

Если мне нужен журнал экспериментов, включаю MLflow отдельно:

```bash
uv sync --extra tracking
uv run titanic-mlops train --mlflow
uv run mlflow ui
```

Запуск без флага `--mlflow` не требует сервера MLflow. Сравнение моделей доступно в обычном CSV независимо от MLflow.

## 6. Docker и API

Docker использую **после обучения**, чтобы проверить инференс в отдельном окружении. Сначала сохраняю `artifacts/model.joblib`. Затем запускаю один из вариантов:

```bash
# Обычный Python-запуск
uv run uvicorn titanic_mlops.api:app --host 127.0.0.1 --port 8000

# Или контейнер (не одновременно с предыдущей командой)
docker compose up --build -d
```

Сервис предоставляет `GET /health`, `GET /ready`, `POST /predict`. Точка `/ready` возвращает 503, если модели нет. Контейнер получает `artifacts/` через том только для чтения и **не обучает** модель. В `/predict` передаю те же исходные восемь полей, что и при обучении: `Pclass`, `Name`, `Sex`, `Age`, `SibSp`, `Parch`, `Fare`, `Embarked`.

## 7. DVC и Airflow

DVC описывает воспроизводимые зависимости между проверкой CSV, обучением и созданием ответа. Использую его после скачивания данных:

```bash
uv tool install dvc
dvc init --subdir  # только при первой настройке
# затем запускаю граф
dvc repro
dvc dag
```

Airflow добавляю отдельно, только чтобы изучить автоматизацию многошаговой обработки. Его DAG вызывает тот же Python-код и запускается вручную, а не каждый раз при HTTP-запросе. Запуск через `docker compose -f airflow/compose.yaml up --build -d` требует Docker и отдельной памяти.

## Что проверила

Я проверяю код на синтетических данных и собираю Python-пакет локально. Реальный конкурсный датасет, Docker Engine, DVC с remote и работающий Airflow требуют отдельной проверки. Все ограничения и архитектурные решения подробно описала в [документе](docs/ARCHITECTURE.md).
