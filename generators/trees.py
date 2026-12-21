"""Seeded vanilla-tree modules, including an original giant landmark tree."""
from __future__ import annotations

from core.builder import BlockVolume
from core.noise import random_for


TREE_KINDS = ("oak", "spruce", "birch", "dark_oak", "mangrove", "cherry")


def make_tree(seed: int = 0, kind: str = "oak", giant: bool = False) -> BlockVolume:
    """Build a tree with roots, trunk, branches, and a layered leaf crown."""
    if kind not in TREE_KINDS:
        raise ValueError(f"kind must be one of {TREE_KINDS}")
    rng = random_for("tree", seed, kind, giant)
    if giant:
        size, center, trunk_height, crown_radius = 35, 17, int(rng.integers(25, 32)), 8
        volume = BlockVolume((size, 52, size))
    else:
        size, center, trunk_height, crown_radius = 17, 8, int(rng.integers(8, 13)), int(rng.integers(4, 6))
        volume = BlockVolume((size, 24, size))
    log = f"minecraft:{kind}_log"
    leaves = f"minecraft:{kind}_leaves"
    # Roots remain at the foundation layer and visually tie the trunk to soil.
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        volume.line3d((center, 0, center), (center + dx * 3, 0, center + dz * 3), log)
    volume.box(center - 1, 0, center - 1, 3, 2, 3, log)
    volume.box(center, 2, center, 1, trunk_height - 2, 1, log)
    if giant:
        # Buttress roots and asymmetric branches make the giant tree a landmark.
        for dx, dz in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            volume.line3d((center, 2, center), (center + dx * 7, 0, center + dz * 7), log, thickness=2)
        for index in range(6):
            angle = index * 1.047 + float(rng.random()) * 0.3
            import math
            end = (int(round(center + math.cos(angle) * 10)), trunk_height - 5 + index % 3, int(round(center + math.sin(angle) * 10)))
            volume.line3d((center, trunk_height - 8, center), end, log, thickness=1)
            volume.fill_sphere(end, 4, leaves, hollow=True)
    # Layered crowns avoid a single spherical blob.
    volume.fill_sphere((center, trunk_height + 1, center), crown_radius, leaves, hollow=True)
    volume.fill_sphere((center - 2, trunk_height - 2, center + 1), max(3, crown_radius - 2), leaves, hollow=True)
    volume.fill_sphere((center + 2, trunk_height - 1, center - 1), max(3, crown_radius - 2), leaves, hollow=True)
    volume.set((center, 1, center), "minecraft:dirt")
    if giant:
        volume.set((center, trunk_height + crown_radius + 2, center), "minecraft:lantern")
        volume.set((center - 5, trunk_height, center + 4), "minecraft:cave_vines_plant[berries=true]")
        volume.set((center + 5, trunk_height - 2, center - 3), "minecraft:cave_vines_plant[berries=true]")
    return volume


def forest_edge(seed: int = 0, count: int = 5) -> BlockVolume:
    """Build a small irregular forest edge without filling a whole region."""
    if count < 1:
        raise ValueError("count must be positive")
    rng = random_for("forest-edge", seed, count)
    volume = BlockVolume((count * 9 + 9, 28, 20))
    for index in range(count):
        tree = make_tree(seed + index * 17, kind=TREE_KINDS[index % len(TREE_KINDS)])
        volume.blit(tree, (index * 9, 0, 1 + int(rng.integers(0, 3))), clip=True)
    return volume
