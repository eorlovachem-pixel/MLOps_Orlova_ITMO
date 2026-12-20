"""Проверяю доступность устройства. Драйвер ставится на хосте."""

import json

import torch


def diagnose():
    return {
        "cuda_available": torch.cuda.is_available(),
        "gpu_count": torch.cuda.device_count(),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    }


if __name__ == "__main__":
    print(json.dumps(diagnose(), ensure_ascii=False))
