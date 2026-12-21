"""Original ancient ruins and a compact dungeon module."""
from __future__ import annotations

from core.builder import BlockVolume
from core.noise import random_for


def make_ruins(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build broken walls, a mossy courtyard, and a descending dungeon stair."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    rng = random_for("ruins", seed)
    volume = BlockVolume((50, 36, 50))
    stone = "minecraft:cracked_stone_bricks"
    moss = "minecraft:mossy_stone_bricks"
    # Raised local floor leaves room for a dungeon below it in the module.
    volume.box(5, 7, 5, 40, 2, 40, "minecraft:cobblestone")
    volume.box(8, 9, 8, 34, 1, 34, "minecraft:stone_bricks")
    # Broken perimeter walls with seeded gaps and moss variation.
    for x in range(6, 44):
        for z in (6, 43):
            height = int(rng.integers(2, 10))
            if rng.random() < 0.18:
                height = 0
            for y in range(9, 9 + height):
                volume.set((x, y, z), moss if rng.random() < 0.3 else stone)
    for z in range(6, 44):
        for x in (6, 43):
            height = int(rng.integers(2, 9))
            if rng.random() < 0.2:
                height = 0
            for y in range(9, 9 + height):
                volume.set((x, y, z), moss if rng.random() < 0.35 else stone)
    # A broken arch and a few standing columns.
    volume.arch((17, 9, 42), width=16, height=12, facing="south", value=stone)
    for x, z in ((13, 14), (36, 14), (13, 35), (36, 35)):
        volume.box(x, 9, z, 2, int(rng.integers(5, 13)), 2, stone)
        volume.set((x, 12, z), "minecraft:moss_block")
    # Dungeon access descends from the courtyard through an actual open
    # stairwell.  The previous solid floor covered this shaft and made the
    # dungeon unreachable; the top step now meets the courtyard at y=9.
    volume.box(21, 0, 21, 9, 1, 9, "minecraft:deepslate_bricks")
    volume.box(24, 1, 24, 3, 9, 9, "minecraft:air")
    volume.stairs((25, 9, 32), "north", 9, "minecraft:cobblestone_stairs", rise=-1)
    volume.box(23, 1, 24, 1, 9, 9, "minecraft:deepslate")
    volume.box(27, 1, 24, 1, 9, 9, "minecraft:deepslate")
    for x, z in ((22, 22), (28, 22), (22, 28), (28, 28)):
        volume.box(x, 1, z, 1, 6, 1, "minecraft:deepslate")
    volume.set((22, 2, 24), "minecraft:soul_lantern")
    volume.set((28, 1, 24), "minecraft:chest")
    # Moss, vines, and a small amethyst vein make the ruin readable but not a
    # copy of any existing dungeon layout.
    for _ in range(18):
        x = int(rng.integers(8, 42))
        z = int(rng.integers(8, 42))
        volume.set((x, 10, z), "minecraft:moss_block" if rng.random() < 0.5 else "minecraft:vine")
    volume.fill_sphere((39, 12, 38), 2, "minecraft:amethyst_block", hollow=True)
    volume.set((39, 15, 38), "minecraft:amethyst_cluster")
    return volume.rotate((rotation // 90) % 4)
