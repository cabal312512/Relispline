"""Deterministic synthetic data. The sampled polylines are the ground truth.

The ``spikes`` and ``irregular`` families are built directly as two series,
independently of the center/gap construction used by the other six families.
No curve is normalized independently.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np


CONFIG_PATH = Path(__file__).with_name("config.json")


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def make_dataset(family: str, n: int, seed: int) -> dict:
    """Return finite float64 arrays and generation metadata for one fixed case."""
    if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 2:
        raise ValueError("n must be an integer at least 2")
    families = load_config()["families"]
    if family not in families:
        raise ValueError(f"unknown dataset family {family!r}; choose from {families}")
    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, 1.0, n)
    x = t.copy()
    phase = rng.uniform(-0.2, 0.2)
    c = 0.8 * np.sin(2 * np.pi * (3 * t + phase))
    c += 0.23 * np.sin(2 * np.pi * 17 * t) + 0.02 * rng.standard_normal(n)
    construction = "center_gap"
    if family == "separated":
        c += 0.5 * np.sin(2 * np.pi * 41 * t)
        d = 0.2 + 0.1 * np.square(np.sin(2 * np.pi * 7 * t))
    elif family == "few_crossings":
        d = 0.7 * np.sin(2 * np.pi * (1.5 * t + 0.137 + phase))
    elif family == "dense_crossings":
        d = 0.4 * np.sin(2 * np.pi * (min(43, n / 6) * t + 0.193))
    elif family == "touching":
        d = 0.1 + 0.35 * np.square(np.sin(2 * np.pi * 2 * t))
        d[np.unique(np.linspace(0, n - 1, min(n, 7)).astype(int))] = 0.0
    elif family == "overlap":
        d = 0.3 + 0.1 * np.sin(2 * np.pi * 2 * t)
        for lo, hi in ((0.18, 0.32), (0.62, 0.79)):
            d[(t >= lo) & (t <= hi)] = 0.0
        # End equality is intentional and is not a crossing.
        d[0] = d[-1] = 0.0
    elif family == "tiny_gap":
        d = 1e-11 * (1.0 + 0.2 * np.sin(2 * np.pi * 9 * t))
        d[n // 3 : 2 * n // 3] *= -1
    elif family == "spikes":
        construction = "direct_series"
        saw = 2 * ((t * 13) % 1.0) - 1
        a = saw + 0.08 * rng.standard_normal(n)
        b = 0.7 * saw + 0.15 + 0.09 * rng.standard_normal(n)
        spike_indices = rng.choice(n, size=min(n, max(2, n // 35)), replace=False)
        a[spike_indices] += rng.choice([-3.0, 3.0], len(spike_indices))
        b[np.roll(spike_indices, 1)] += rng.choice([-2.0, 2.0], len(spike_indices))
    elif family == "irregular":
        construction = "direct_series"
        x = np.cumsum(np.exp(rng.uniform(-6, 1, n)))
        x -= x[0]
        x /= x[-1]
        a = np.sin(19 * x) + 0.2 * np.cos(71 * x) + 0.03 * rng.standard_normal(n)
        b = np.sin(19 * x + 0.5) + 0.15 * np.sin(53 * x) + 0.02 * rng.standard_normal(n)
    if construction == "center_gap":
        a, b = c - d / 2, c + d / 2
    return {
        "x": np.asarray(x, dtype=np.float64),
        "a": np.asarray(a, dtype=np.float64),
        "b": np.asarray(b, dtype=np.float64),
        "family": family,
        "n": int(n),
        "seed": int(seed),
        "construction": construction,
        "ground_truth": "sampled_piecewise_linear",
    }


def epsilon_for(data: dict, ratio: float) -> float:
    """Use the joint vertical range; constants yield epsilon zero explicitly."""
    if not np.isfinite(ratio) or ratio < 0:
        raise ValueError("epsilon ratio must be finite and nonnegative")
    joint_range = max(float(np.max(data["a"])), float(np.max(data["b"])))
    joint_range -= min(float(np.min(data["a"])), float(np.min(data["b"])))
    return float(ratio * joint_range)


def cases_for(profile: str, partition: str = "all") -> list[dict]:
    cfg = load_config()
    if profile not in cfg["profiles"]:
        raise ValueError(f"unknown profile {profile!r}")
    if partition not in ("all", "development", "heldout"):
        raise ValueError("partition must be all, development, or heldout")
    if profile == "exact":
        return [dict(c) for c in cfg["exact_cases"] if partition in ("all", c["partition"])]
    selected = cfg["profiles"][profile]
    cases = []
    # Freeze is enforced by the runner before any held-out cases execute.
    # Interleave seed partitions and sizes so a partial run samples both.
    seeds = {part: selected.get(f"{part}_seeds", cfg[f"{part}_seeds"])
             for part in ("development", "heldout")}
    for position in range(max(map(len, seeds.values()))):
        for part in ("heldout", "development"):
            if partition not in ("all", part) or position >= len(seeds[part]):
                continue
            seed = seeds[part][position]
            for family in cfg["families"]:
                for size in selected["sizes"]:
                    cases.append({"family": family, "n": size, "seed": seed, "partition": part})
    return cases
