"""Windmill landmark wrapper."""
from __future__ import annotations

from core.builder import BlockVolume
from generators.towers import make_windmill


def make_windmill_landmark(seed: int = 0, scale: int = 1, rotation: int = 0) -> BlockVolume:
    return make_windmill(seed=seed, scale=scale, rotation=rotation)
