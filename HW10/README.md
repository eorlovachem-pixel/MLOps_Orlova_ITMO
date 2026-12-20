# ДЗ №10. Обучение в контейнере и работа с GPU

Я разобралась, как дать PyTorch доступ к NVIDIA GPU из Docker. Добавила диагностику CUDA и отдельную конфигурацию Compose. Если видеокарты нет, могу запустить обучение на CPU.

## Как я выбираю устройство

Обучаю тот же классификатор Wine с 13 химическими признаками и тремя классами. В модуле `wine_mlops.core` предусмотрен параметр `device`, который принимает `auto`, `cpu` или `cuda`. При значении `auto` PyTorch выбирает CUDA только при её доступности; в противном случае используется CPU. Если я явно указываю `cuda`, но `torch.cuda.is_available()` возвращает `False`, обучение останавливается с понятной ошибкой.

Даже если в образе есть CUDA, контейнер может не увидеть GPU. Проверяю драйвер на хосте, доступ к устройству и библиотеки PyTorch.

## Где устанавливается драйвер

Драйвер NVIDIA я устанавливаю на хосте, а не в контейнере. На Linux доступ к GPU настраиваю через NVIDIA Container Toolkit. На Windows с Docker Desktop использую WSL 2. В контейнере нужны подходящие библиотеки CUDA и PyTorch, но не отдельный драйвер ядра.

```mermaid
flowchart TB
    A["Приложение PyTorch в контейнере"] --> B["Библиотеки CUDA Runtime"]
    B --> C["Доступ к устройству через Docker"]
    C --> D["Драйвер NVIDIA на хосте"]
    D --> E["Физическая видеокарта"]
```

## Что реализовала

В `src/wine_mlops/gpu.py` я добавила диагностику `torch.cuda.is_available()`, количества устройств и имени первой видеокарты. Данные выводятся в JSON. В `compose.gpu.yaml` включила параметр `gpus: all` для сервиса обучения и переменные `NVIDIA_VISIBLE_DEVICES` и `NVIDIA_DRIVER_CAPABILITIES`.

Основной `compose.yaml` запускает обучение и сервис на обычном компьютере. GPU-конфигурацию я подключаю как дополнительный файл. При объединении конфигураций сервис обучения получает доступ к GPU, если Docker и хост действительно поддерживают этот режим.
В GPU-конфигурации явно задаю `--device cuda`, чтобы ошибка доступа к GPU не привела к незаметному обучению на CPU.

## Запуск

```bash
cd HW10
uv sync --group dev --extra serve
uv run --extra serve pytest -q

# Проверяю драйвер на хосте
nvidia-smi

# Проверяю, что Docker видит видеокарту
docker run --rm --gpus all ubuntu nvidia-smi

# Проверяю CUDA внутри контейнера обучения
docker compose -f compose.yaml -f compose.gpu.yaml run --build --rm train python -m wine_mlops.gpu

# Запускаю Compose с конфигурацией GPU
docker compose -f compose.yaml -f compose.gpu.yaml config
docker compose -f compose.yaml -f compose.gpu.yaml up --build
```

Если видеокарты NVIDIA нет, использую только основной `compose.yaml`:

```bash
docker compose up --build
```

Одного `nvidia-smi` на компьютере недостаточно. Мне нужно увидеть, что PyTorch внутри контейнера возвращает `cuda_available: true`. Это и будет проверкой доступа к GPU для приложения.

## Как я оцениваю результат

Модуль диагностики возвращает `cuda_available`, `gpu_count` и `gpu_name`. Если CUDA недоступна, это не означает, что учебный ML-проект полностью сломан: его можно воспроизвести на CPU. Но такой запуск не подтверждает корректность GPU-режима.

На небольшом наборе Wine накладные расходы могут превысить выигрыш от GPU. Для сравнения времени нужны одинаковые данные и предварительный прогрев.

## Вывод

Я разделила проверку драйвера, Docker и PyTorch. Теперь могу понять, на каком уровне пропал доступ к видеокарте.

## Источники

https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/

https://docs.docker.com/desktop/features/gpu/

https://docs.pytorch.org/docs/stable/cuda.html
