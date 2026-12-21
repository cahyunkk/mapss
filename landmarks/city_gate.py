"""Original fortified city gate for Aeria's capital."""
from __future__ import annotations

from core.builder import BlockVolume


def make_city_gate(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a twin-towered gate with a road passage and portcullis."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    volume = BlockVolume((60, 35, 24))
    stone = "minecraft:stone_bricks"
    trim = "minecraft:cobblestone"
    volume.box(2, 0, 2, 56, 2, 20, trim)
    # Curtain wall sections leave a real central passage.
    volume.box(5, 2, 8, 20, 14, 7, stone, hollow=True)
    volume.box(35, 2, 8, 20, 14, 7, stone, hollow=True)
    volume.box(25, 12, 8, 10, 4, 7, stone)
    volume.battlements(5, 16, 8, 50, 7, trim)
    for cx in (12, 47):
        volume.fill_cylinder((cx, 2, 11), 6, 25, stone, hollow=True)
        volume.ring((cx, 26, 11), 6, trim, thickness=1)
        volume.fill_dome((cx, 27, 11), 6, "minecraft:dark_oak_stairs")
        for level in (9, 15, 21):
            volume.set((cx, level, 16), "minecraft:iron_bars")
    # Passage, gate arch, and iron portcullis.
    volume.box(25, 2, 7, 10, 10, 10, "minecraft:air")
    volume.arch((24, 2, 14), width=12, height=11, facing="south", value=trim)
    for x in range(26, 35, 2):
        volume.box(x, 3, 10, 1, 8, 1, "minecraft:iron_bars")
    volume.box(24, 12, 7, 12, 2, 10, trim)
    for x in (19, 39):
        volume.box(x, 5, 15, 1, 8, 1, "minecraft:red_banner[rotation=0]")
        volume.set((x, 9, 17), "minecraft:lantern")
    # Road continues through the module in both directions.
    volume.box(27, 0, 0, 6, 1, 24, "minecraft:gravel")
    volume.box(25, 1, 0, 10, 1, 3, "minecraft:cobblestone")
    volume.box(25, 1, 21, 10, 1, 3, "minecraft:cobblestone")
    return volume.rotate((rotation // 90) % 4)
