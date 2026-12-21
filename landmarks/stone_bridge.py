"""Large original stone bridge module."""
from __future__ import annotations

from core.builder import BlockVolume


def make_stone_bridge(length: int = 32, width: int = 9) -> BlockVolume:
    """Build an arched bridge with rails, piers, and lantern posts."""
    if length < 8 or width < 3:
        raise ValueError("bridge dimensions are too small")
    volume = BlockVolume((width + 8, 18, length + 8))
    volume.bridge_arch((4, 6, 4), length=length, width=width, value="minecraft:stone_bricks", direction="south")
    for z in (4, length + 3):
        # Solid bank footings keep the end piers and arch abutments connected
        # to the local foundation instead of leaving them in mid-air.
        volume.box(3, 0, z, width + 2, 6, 1, "minecraft:cobblestone")
        for x in (3, width + 4):
            volume.box(x, 6, z, 1, 6, 1, "minecraft:cobblestone")
            volume.set((x, 12, z), "minecraft:lantern")
    return volume
