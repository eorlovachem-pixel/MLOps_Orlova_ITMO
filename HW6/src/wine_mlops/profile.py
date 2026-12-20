"""Профилирую forward/backward на CPU без сохранения персональных данных."""

import argparse
import json
from pathlib import Path

import torch

from wine_mlops.core import data, make_model


def measure(steps=4, output="reports/generated/profile.json"):
    if steps < 1:
        raise ValueError("steps должен быть положительным")
    x, _, y, _, _, _ = data()
    model = make_model()
    opt = torch.optim.Adam(model.parameters(), lr=0.01)
    features = torch.from_numpy(x)
    targets = torch.from_numpy(y)
    with torch.profiler.profile(
        activities=[torch.profiler.ProfilerActivity.CPU], record_shapes=True, profile_memory=True
    ) as profiler:
        for _ in range(steps):
            opt.zero_grad()
            loss = torch.nn.functional.cross_entropy(model(features), targets)
            loss.backward()
            opt.step()
            profiler.step()
    summary = {
        "steps": steps,
        "operators": len(profiler.key_averages()),
        "total_cpu_us": float(sum(ev.self_cpu_time_total for ev in profiler.key_averages())),
    }
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--steps", type=int, default=4)
    a = p.parse_args()
    print(measure(a.steps))
