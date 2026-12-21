"""Watchtower landmark wrapper."""
from __future__ import annotations

from core.builder import BlockVolume
from generators.towers import make_watchtower


def make_watchtower_landmark(seed: int = 0, height: int = 13, rotation: int = 0) -> BlockVolume:
    return make_watchtower(seed=seed, height=height, rotation=rotation)
