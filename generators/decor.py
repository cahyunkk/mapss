"""Small reusable decorations and roadside props."""
from __future__ import annotations

from core.builder import BlockVolume


def lantern_post(height: int = 4) -> BlockVolume:
    """Build a wooden lamppost with a lantern and a small sign board."""
    if height < 2:
        raise ValueError("height must be at least 2")
    volume = BlockVolume((7, height + 4, 7))
    volume.box(2, 0, 2, 3, 1, 3, "minecraft:cobblestone")
    volume.box(3, 1, 3, 1, height, 1, "minecraft:oak_log")
    volume.set((3, height + 1, 3), "minecraft:lantern")
    volume.box(4, height - 1, 3, 2, 2, 1, "minecraft:oak_planks")
    return volume


def signpost() -> BlockVolume:
    """Build an original arrow-shaped signpost (text is added by the map manifest)."""
    volume = BlockVolume((9, 7, 5))
    volume.box(3, 0, 2, 1, 5, 1, "minecraft:oak_log")
    volume.box(2, 4, 2, 5, 2, 1, "minecraft:oak_planks")
    volume.set((7, 5, 2), "minecraft:oak_planks")
    volume.set((1, 4, 2), "minecraft:oak_planks")
    return volume


def guard_post() -> BlockVolume:
    """Build a compact roadside guard post with a brazier-like lantern."""
    volume = BlockVolume((13, 12, 13))
    volume.box(2, 0, 2, 9, 1, 9, "minecraft:cobblestone")
    volume.box(3, 1, 3, 7, 5, 7, "minecraft:oak_planks", hollow=True)
    volume.box(2, 6, 2, 9, 1, 9, "minecraft:dark_oak_planks")
    volume.set((6, 7, 6), "minecraft:lantern")
    volume.fence_line((1, 1, 11), (11, 1, 11), "minecraft:oak_fence")
    volume.set((10, 2, 10), "minecraft:red_banner[rotation=0]")
    return volume


def cart() -> BlockVolume:
    """Build a seeded-looking wooden cart with wheels and cargo."""
    volume = BlockVolume((11, 7, 7))
    volume.box(1, 2, 1, 8, 2, 5, "minecraft:oak_planks", hollow=True)
    volume.box(1, 4, 1, 8, 1, 5, "minecraft:air")
    for x in (2, 7):
        volume.ring((x, 2, 0), 2, "minecraft:oak_log", thickness=1, axis="x")
        volume.ring((x, 2, 6), 2, "minecraft:oak_log", thickness=1, axis="x")
    volume.box(3, 4, 2, 4, 2, 3, "minecraft:hay_block")
    volume.line3d((9, 2, 3), (10, 1, 3), "minecraft:oak_log")
    return volume


def well() -> BlockVolume:
    """Build a stone well with a little pitched cover."""
    volume = BlockVolume((13, 13, 13))
    volume.ring((6, 0, 6), 4, "minecraft:cobblestone", thickness=2)
    volume.ring((6, 1, 6), 3, "minecraft:water", thickness=1)
    for x in (2, 10):
        volume.box(x, 1, 6, 1, 6, 1, "minecraft:oak_log")
    volume.pitched_roof((1, 7, 3), 11, 7, "minecraft:dark_oak_stairs", ridge_axis="x")
    volume.set((6, 5, 6), "minecraft:chain")
    volume.set((6, 4, 6), "minecraft:barrel")
    return volume


def dock(length: int = 16) -> BlockVolume:
    """Build a wooden pier with pilings; water is supplied by the real site."""
    if length < 4:
        raise ValueError("dock length must be at least 4")
    volume = BlockVolume((9, 7, length + 4))
    volume.box(1, 2, 1, 7, 1, length + 2, "minecraft:oak_planks")
    for z in range(1, length + 3, 4):
        for x in (1, 7):
            volume.box(x, 0, z, 1, 4, 1, "minecraft:spruce_log")
    volume.fence_line((1, 3, 1), (1, 3, length + 2), "minecraft:spruce_fence")
    volume.set((4, 3, length + 1), "minecraft:lantern")
    return volume


def statue() -> BlockVolume:
    """Build an original abstract winged guardian statue."""
    volume = BlockVolume((17, 25, 13))
    volume.box(3, 0, 2, 11, 3, 9, "minecraft:stone_bricks")
    volume.box(6, 3, 4, 5, 9, 5, "minecraft:stone")
    volume.fill_sphere((8, 14, 6), 3, "minecraft:stone")
    volume.line3d((5, 10, 6), (1, 17, 6), "minecraft:stone", thickness=2)
    volume.line3d((11, 10, 6), (15, 17, 6), "minecraft:stone", thickness=2)
    volume.box(7, 18, 5, 3, 3, 3, "minecraft:gold_block")
    volume.set((8, 21, 6), "minecraft:lantern")
    return volume
