"""Deterministic, seed-based noise helpers used for decoration and variation.

These helpers do not replace Minecraft's terrain generator.  They only make
module variation reproducible and independent of Python's randomized hash().
"""
from __future__ import annotations

import hashlib
import math
from typing import Iterable

import numpy as np


def stable_seed(*parts: object) -> int:
    """Return a stable unsigned 64-bit seed from any serializable parts."""
    payload = "|".join(str(part) for part in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def random_for(*parts: object) -> np.random.Generator:
    """Create a local PCG64 generator without touching global random state."""
    return np.random.default_rng(stable_seed(*parts))


def value_noise_2d(x: np.ndarray, z: np.ndarray, seed: int, scale: float = 1.0) -> np.ndarray:
    """Small deterministic bilinear value-noise field in the range [-1, 1]."""
    if scale <= 0:
        raise ValueError("scale must be positive")
    x = np.asarray(x, dtype=np.float64) / scale
    z = np.asarray(z, dtype=np.float64) / scale
    xi = np.floor(x).astype(np.int64)
    zi = np.floor(z).astype(np.int64)
    xf = x - xi
    zf = z - zi
    xf = xf * xf * (3 - 2 * xf)
    zf = zf * zf * (3 - 2 * zf)

    def hash01(ix: np.ndarray, iz: np.ndarray) -> np.ndarray:
        # A fixed integer hash, vectorized and independent of process hash seed.
        h = (ix.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ (
            iz.astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F)
        ) ^ np.uint64(seed & 0xFFFFFFFFFFFFFFFF)
        h ^= h >> np.uint64(30)
        h *= np.uint64(0xBF58476D1CE4E5B9)
        h ^= h >> np.uint64(27)
        h *= np.uint64(0x94D049BB133111EB)
        h ^= h >> np.uint64(31)
        return (h & np.uint64(0xFFFFFFFF)).astype(np.float64) / 4294967295.0

    a = hash01(xi, zi)
    b = hash01(xi + 1, zi)
    c = hash01(xi, zi + 1)
    d = hash01(xi + 1, zi + 1)
    top = a * (1 - xf) + b * xf
    bottom = c * (1 - xf) + d * xf
    return (top * (1 - zf) + bottom * zf) * 2.0 - 1.0


def smoothstep(edge0: float, edge1: float, value: float) -> float:
    """Hermite interpolation used by terrain blending."""
    if edge0 == edge1:
        return 0.0 if value < edge0 else 1.0
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def weighted_choice(rng: np.random.Generator, choices: Iterable[tuple[float, object]]) -> object:
    """Choose an object using non-negative weights."""
    items = list(choices)
    if not items:
        raise ValueError("choices cannot be empty")
    weights = np.asarray([max(0.0, float(weight)) for weight, _ in items], dtype=np.float64)
    if weights.sum() <= 0:
        raise ValueError("at least one choice must have a positive weight")
    index = int(rng.choice(len(items), p=weights / weights.sum()))
    return items[index][1]


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
