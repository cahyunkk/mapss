"""Original compact hill fort for Aeria's outposts."""
from __future__ import annotations

from core.builder import BlockVolume


def make_fort(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a small fortified courtyard with a lit keep and one gate."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    # The seed is intentionally part of the API even though this compact design
    # uses a fixed structural layout; callers can vary props through generators.
    _ = seed
    volume = BlockVolume((56, 48, 56))
    wall = "minecraft:stone_bricks"
    old_wall = "minecraft:mossy_stone_bricks"
    trim = "minecraft:cobblestone"
    volume.box(4, 0, 4, 48, 2, 48, trim)
    # Perimeter walls, with a single south gate left open.
    for x in range(5, 51):
        volume.box(x, 2, 5, 1, 12, 3, wall)
        if not 22 <= x <= 33:
            volume.box(x, 2, 48, 1, 12, 3, wall)
        if x % 2 == 0:
            volume.set((x, 14, 6), trim)
            if not 22 <= x <= 33:
                volume.set((x, 14, 49), trim)
    for z in range(8, 48):
        volume.box(5, 2, z, 3, 12, 1, wall)
        volume.box(48, 2, z, 3, 12, 1, wall)
        if z % 2 == 0:
            volume.set((6, 14, z), trim)
            volume.set((49, 14, z), trim)
    for cx, cz in ((9, 9), (46, 9), (9, 46), (46, 46)):
        volume.fill_cylinder((cx, 2, cz), 4, 18, old_wall, hollow=True)
        volume.ring((cx, 20, cz), 4, trim, thickness=1)
        volume.fill_dome((cx, 21, cz), 3, "minecraft:dark_oak_stairs")
    volume.box(22, 2, 48, 12, 12, 3, "minecraft:air")
    volume.arch((22, 2, 45), width=12, height=9, facing="south", value=wall)
    volume.box(26, 2, 38, 4, 1, 10, "minecraft:gravel")
    # Central keep with a real floor, door, windows, and interior light.
    volume.box(17, 2, 17, 22, 1, 22, trim)
    volume.box(18, 3, 18, 20, 20, 20, wall, hollow=True)
    volume.box(19, 3, 19, 18, 1, 18, trim)
    for x in (18, 37):
        for z in (18, 37):
            volume.box(x, 3, z, 1, 20, 1, trim)
    volume.box(25, 3, 37, 6, 5, 1, "minecraft:air")
    volume.door((27, 3, 37), facing="south", value="minecraft:dark_oak_door")
    for level in (8, 14):
        for x in (23, 27, 31):
            volume.set((x, level, 37), "minecraft:glass")
        for z in (23, 27, 31):
            volume.set((18, level, z), "minecraft:glass")
    volume.stepped_roof((17, 23, 17), 22, 22, "minecraft:dark_oak_stairs", layers=5, ridge_axis="z", hip=True, overhang=1)
    volume.set((27, 8, 27), "minecraft:lantern")
    volume.set((27, 12, 27), "minecraft:redstone_lamp")
    # Courtyard props and banners make the small fort distinct from a tower.
    volume.ring((39, 2, 39), 3, trim, thickness=1)
    volume.set((39, 3, 39), "minecraft:lantern")
    for x, z in ((12, 38), (42, 12)):
        volume.box(x, 2, z, 3, 2, 3, "minecraft:oak_planks")
        volume.set((x + 1, 4, z + 1), "minecraft:barrel")
    volume.set((22, 15, 49), "minecraft:red_banner[rotation=0]")
    volume.set((33, 15, 49), "minecraft:blue_banner[rotation=0]")
    return volume.rotate((rotation // 90) % 4)
