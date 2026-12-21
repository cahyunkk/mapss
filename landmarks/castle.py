"""Original Vaeloria castle landmark."""
from __future__ import annotations

from core.builder import BlockVolume


def make_castle(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a layered hill castle with courtyard, keep, throne room and bridge."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    volume = BlockVolume((100, 76, 100))
    wall = "minecraft:stone_bricks"
    old_wall = "minecraft:mossy_stone_bricks"
    trim = "minecraft:cobblestone"
    wood = "minecraft:dark_oak_planks"
    # A broad foundation is local to the castle footprint, not a terrain flatten.
    volume.box(7, 0, 7, 86, 2, 86, trim)
    volume.box(11, 2, 11, 78, 1, 78, wall)
    # Outer curtain wall and layered inner wall.
    volume.box(10, 2, 10, 80, 18, 80, wall, hollow=True)
    volume.box(18, 2, 18, 64, 10, 64, old_wall, hollow=True)
    volume.battlements(10, 20, 10, 80, 80, trim)
    volume.battlements(18, 12, 18, 64, 64, old_wall)
    # Corner towers with distinct caps and arrow slits.
    for cx, cz in ((17, 17), (82, 17), (17, 82), (82, 82)):
        volume.fill_cylinder((cx, 2, cz), 7, 27, wall, hollow=True)
        volume.ring((cx, 27, cz), 7, trim, thickness=2)
        volume.battlements(cx - 6, 28, cz - 6, 13, 13, trim)
        volume.fill_dome((cx, 29, cz), 6, "minecraft:dark_oak_stairs")
        for level in (9, 15, 21):
            volume.set((cx, level, cz + 6), "minecraft:iron_bars")
    # South gate opening and twin gate towers.
    volume.box(43, 2, 88, 14, 12, 4, "minecraft:air")
    for cx in (39, 60):
        volume.fill_cylinder((cx, 2, 86), 5, 23, wall, hollow=True)
        volume.ring((cx, 24, 86), 5, trim, thickness=1)
        volume.fill_dome((cx, 25, 86), 5, "minecraft:dark_oak_stairs")
    for x in range(45, 56, 2):
        volume.box(x, 3, 89, 1, 9, 1, "minecraft:iron_bars")
    volume.box(43, 12, 88, 14, 2, 4, trim)
    # Central keep with buttresses, windows, and a high roof silhouette.
    volume.box(32, 2, 32, 36, 2, 36, trim)
    volume.box(35, 4, 35, 30, 31, 30, wall, hollow=True)
    for x in (35, 64):
        for z in (35, 64):
            volume.box(x, 4, z, 1, 34, 1, trim)
    for x in (31, 65):
        for z in range(39, 63, 6):
            volume.box(x, 4, z, 1, 23, 2, old_wall)
    for z in (31, 65):
        for x in range(39, 63, 6):
            volume.box(x, 4, z, 2, 23, 1, old_wall)
    for level in (11, 18, 25):
        for x in (40, 49, 58):
            volume.set((x, level, 64), "minecraft:glass")
            volume.set((x, level + 1, 64), "minecraft:iron_bars")
        for z in (40, 49, 58):
            volume.set((35, level, z), "minecraft:glass")
    volume.box(42, 4, 63, 6, 5, 3, "minecraft:air")
    volume.door((45, 4, 64), facing="south", value="minecraft:dark_oak_door")
    # A fortified roof deck and a taller central tower keep the silhouette
    # castle-like instead of turning the keep into one oversized house roof.
    volume.box(33, 35, 33, 34, 2, 34, trim)
    volume.battlements(33, 37, 33, 34, 34, trim)
    volume.box(43, 37, 43, 14, 18, 14, wall, hollow=True)
    for x in (43, 56):
        for z in (43, 56):
            volume.box(x, 37, z, 1, 19, 1, trim)
    volume.battlements(43, 55, 43, 14, 14, trim)
    volume.stepped_roof((41, 56, 41), 18, 18, "minecraft:dark_oak_stairs", layers=7, ridge_axis="z", hip=True, overhang=1)
    volume.set((50, 63, 50), "minecraft:gold_block")
    for x, z in ((38, 38), (61, 38), (38, 61), (61, 61)):
        volume.fill_cylinder((x, 37, z), 3, 12, old_wall, hollow=True)
        volume.ring((x, 48, z), 3, trim, thickness=1)
        volume.fill_dome((x, 49, z), 3, "minecraft:dark_oak_stairs")
    for level in (42, 48):
        for x in (46, 50, 54):
            volume.set((x, level, 56), "minecraft:glass")
            volume.set((x, level + 1, 56), "minecraft:iron_bars")
    # Throne room: a raised dais, gold throne, banners, and sufficient light.
    volume.box(43, 5, 42, 14, 1, 14, "minecraft:dark_oak_planks")
    volume.box(47, 6, 43, 6, 2, 5, "minecraft:stone_bricks")
    volume.box(48, 8, 44, 4, 4, 2, "minecraft:gold_block")
    volume.box(49, 12, 44, 2, 3, 1, "minecraft:iron_block")
    for x in (39, 60):
        volume.box(x, 7, 43, 1, 8, 1, "minecraft:red_banner[rotation=0]")
        volume.set((x, 10, 55), "minecraft:lantern")
    # Arched approach bridge; the world pipeline can replace it with a hanging
    # bridge variant when the selected site actually has a ravine.
    volume.bridge_arch((45, 4, 88), length=12, width=10, value=trim, direction="south")
    # Courtyard props and a central original fountain.
    volume.ring((50, 3, 50), 6, trim, thickness=1)
    volume.ring((50, 4, 50), 4, "minecraft:water", thickness=1)
    volume.set((50, 7, 50), "minecraft:lantern")
    for x, z in ((25, 50), (74, 50), (50, 25), (50, 74)):
        volume.box(x - 1, 3, z - 1, 3, 3, 3, wood)
        volume.set((x, 6, z), "minecraft:lantern")
    return volume.rotate((rotation // 90) % 4)
