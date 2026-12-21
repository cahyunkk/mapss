"""Giant-tree landmark wrapper with an explicit original name."""
from __future__ import annotations

from core.builder import BlockVolume
from generators.trees import make_tree


def make_giant_tree(seed: int = 0) -> BlockVolume:
    """Return the large, branching Aeria landmark tree."""
    return make_tree(seed=seed, kind="oak", giant=True)
