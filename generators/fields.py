"""Parameterised fields, orchards, and rural decorations."""
from __future__ import annotations

from core.builder import BlockVolume
from core.noise import random_for


CROPS = {
    "wheat": "minecraft:wheat",
    "carrot": "minecraft:carrots",
    "potato": "minecraft:potatoes",
    "beetroot": "minecraft:beetroots",
    "pumpkin": "minecraft:pumpkin",
}


def make_field(seed: int = 0, crop: str = "wheat", width: int = 24, depth: int = 18) -> BlockVolume:
    """Build a fenced field with irrigation, crop rows, and a scarecrow."""
    if crop not in CROPS:
        raise ValueError(f"crop must be one of {tuple(CROPS)}")
    if width < 8 or depth < 8:
        raise ValueError("field dimensions must be at least 8×8")
    rng = random_for("field", seed, crop, width, depth)
    volume = BlockVolume((width + 4, 9, depth + 4))
    x0, z0 = 2, 2
    volume.box(x0 - 1, 0, z0 - 1, width + 2, 1, depth + 2, "minecraft:dirt")
    volume.box(x0, 1, z0, width, 1, depth, "minecraft:farmland")
    # Irrigation channel and crossing planks.
    volume.box(x0 + width // 2, 1, z0, 1, 1, depth, "minecraft:water")
    for z in range(z0 + 2, z0 + depth - 1, 5):
        volume.box(x0 + width // 2 - 1, 2, z, 3, 1, 1, "minecraft:oak_planks")
    for row in range(1, depth - 1, 3):
        for x in range(x0 + 1, x0 + width - 1, 2):
            if x == x0 + width // 2:
                continue
            if rng.random() < 0.88:
                volume.set((x, 2, z0 + row), CROPS[crop])
    # Perimeter fence with a front opening.
    volume.fence_line((x0 - 1, 2, z0 - 1), (x0 + width, 2, z0 - 1), "minecraft:oak_fence")
    volume.fence_line((x0 - 1, 2, z0 - 1), (x0 - 1, 2, z0 + depth), "minecraft:oak_fence")
    volume.fence_line((x0 + width, 2, z0 - 1), (x0 + width, 2, z0 + depth), "minecraft:oak_fence")
    volume.fence_line((x0 - 1, 2, z0 + depth), (x0 + width // 2 - 2, 2, z0 + depth), "minecraft:oak_fence")
    volume.fence_line((x0 + width // 2 + 2, 2, z0 + depth), (x0 + width, 2, z0 + depth), "minecraft:oak_fence")
    # Original block-built scarecrow; no custom entity is required.
    sx, sz = x0 + 3, z0 + 3
    volume.box(sx, 2, sz, 1, 4, 1, "minecraft:oak_log")
    volume.box(sx - 2, 4, sz, 5, 1, 1, "minecraft:oak_log")
    volume.set((sx, 6, sz), "minecraft:pumpkin")
    volume.set((sx - 1, 3, sz), "minecraft:hay_block")
    volume.set((sx + 1, 3, sz), "minecraft:hay_block")
    volume.set((x0 + width - 3, 2, z0 + depth - 3), "minecraft:hay_block")
    return volume


def make_orchard(seed: int = 0, rows: int = 3, columns: int = 4) -> BlockVolume:
    """Build an orchard grid with spaced trees and grass paths."""
    if rows < 1 or columns < 1:
        raise ValueError("orchard dimensions must be positive")
    from generators.trees import make_tree

    volume = BlockVolume((columns * 9 + 5, 26, rows * 9 + 5))
    for row in range(rows):
        for column in range(columns):
            tree = make_tree(seed + row * 31 + column, kind=("oak", "cherry", "birch")[(row + column) % 3])
            volume.blit(tree, (column * 9 + 1, 0, row * 9 + 1), clip=True)
    return volume
