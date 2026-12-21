"""Original crystal spire landmark built only from vanilla blocks."""
from __future__ import annotations

from core.builder import BlockVolume


def make_crystal_tower(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a luminous amethyst/diamond spire with a stone base."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    volume = BlockVolume((35, 68, 35))
    center = 17
    volume.box(7, 0, 7, 21, 2, 21, "minecraft:stone_bricks")
    volume.fill_cylinder((center, 2, center), 7, 8, "minecraft:stone_bricks", hollow=True)
    volume.fill_cylinder((center, 10, center), 4, 30, "minecraft:purple_stained_glass", hollow=True)
    for level in range(12, 40, 5):
        volume.ring((center, level, center), 5, "minecraft:amethyst_block", thickness=1)
        for dx, dz in ((5, 0), (-5, 0), (0, 5), (0, -5)):
            volume.set((center + dx, level + 1, center + dz), "minecraft:amethyst_cluster")
    volume.fill_dome((center, 40, center), 6, "minecraft:amethyst_block")
    volume.line3d((center, 45, center), (center, 59, center), "minecraft:diamond_block")
    volume.fill_sphere((center, 60, center), 3, "minecraft:amethyst_cluster", hollow=True)
    volume.set((center, 64, center), "minecraft:lantern")
    # Four buttress-like crystal clusters connect the spire to its base.
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        volume.line3d((center + dx * 5, 3, center + dz * 5), (center + dx * 10, 12, center + dz * 10), "minecraft:amethyst_block", thickness=2)
        volume.set((center + dx * 10, 13, center + dz * 10), "minecraft:large_amethyst_bud")
    return volume.rotate((rotation // 90) % 4)
