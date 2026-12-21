"""Original Aeria clock tower landmark."""
from __future__ import annotations

from core.builder import BlockVolume


def _clock_face(volume: BlockVolume, center: tuple[int, int, int], axis: str = "z") -> None:
    """Draw a light clock dial with dark hands on a vertical tower face."""
    x, y, z = center
    if axis == "z":
        volume.fill_cylinder(center, 5, 1, "minecraft:white_wool", axis="z")
        volume.ring(center, 5, "minecraft:black_wool", thickness=1, axis="z")
        volume.line3d((x, y, z), (x, y + 3, z), "minecraft:black_wool")
        volume.line3d((x, y, z), (x + 3, y - 1, z), "minecraft:black_wool")
        volume.set((x, y, z), "minecraft:gold_block")
    else:
        volume.fill_cylinder(center, 5, 1, "minecraft:white_wool", axis="x")
        volume.ring(center, 5, "minecraft:black_wool", thickness=1, axis="x")
        volume.line3d((x, y, z), (x, y + 3, z), "minecraft:black_wool")
        volume.line3d((x, y, z), (x, y - 1, z + 3), "minecraft:black_wool")
        volume.set((x, y, z), "minecraft:gold_block")


def make_clock_tower(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a tall clock tower with four dials, balcony and bell spire."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    volume = BlockVolume((30, 84, 30))
    stone = "minecraft:stone_bricks"
    trim = "minecraft:chiseled_stone_bricks"
    volume.box(5, 0, 5, 20, 2, 20, "minecraft:cobblestone")
    volume.box(8, 2, 8, 14, 48, 14, stone, hollow=True)
    for x in (8, 21):
        for z in (8, 21):
            volume.box(x, 2, z, 1, 51, 1, trim)
    for level in (10, 20, 30):
        volume.box(8, level, 8, 14, 1, 14, trim)
        volume.box(14, level + 2, 21, 3, 5, 1, "minecraft:air")
        volume.box(14, level + 2, 21, 1, 5, 1, "minecraft:glass")
    # Four clock faces, oriented on the four vertical sides.
    _clock_face(volume, (15, 39, 22), axis="z")
    _clock_face(volume, (15, 39, 7), axis="z")
    _clock_face(volume, (7, 39, 15), axis="x")
    _clock_face(volume, (22, 39, 15), axis="x")
    # Balcony and belfry.
    volume.box(5, 49, 5, 20, 2, 20, trim)
    volume.battlements(5, 51, 5, 20, 20, trim)
    volume.box(10, 52, 10, 10, 10, 10, stone, hollow=True)
    volume.set((15, 56, 15), "minecraft:bell")
    volume.fill_dome((15, 62, 15), 7, "minecraft:dark_oak_stairs")
    volume.line3d((15, 68, 15), (15, 77, 15), "minecraft:iron_block")
    volume.set((15, 78, 15), "minecraft:gold_block")
    # Entrance and warm interior lighting.
    volume.box(13, 2, 21, 5, 5, 2, "minecraft:air")
    volume.door((15, 2, 22), facing="south", value="minecraft:dark_oak_door")
    volume.set((15, 8, 15), "minecraft:lantern")
    return volume.rotate((rotation // 90) % 4)
