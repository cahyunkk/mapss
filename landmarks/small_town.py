"""Original compact walled town for Aeria's satellite settlements."""
from __future__ import annotations

from core.builder import BlockVolume
from generators.decor import lantern_post, well
from generators.houses import make_house


def make_small_town(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a walled town with two gates, market rows, and four districts."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    volume = BlockVolume((104, 64, 104))
    stone = "minecraft:stone_bricks"
    trim = "minecraft:cobblestone"
    # Only the town footprint is founded; the caller adapts the terrain around it.
    volume.box(4, 0, 4, 96, 2, 96, trim)
    # Curtain walls are segmented around the north and south gate openings.
    for x in range(5, 99):
        if not 46 <= x <= 57:
            volume.box(x, 2, 5, 1, 12, 4, stone)
            volume.box(x, 2, 95, 1, 12, 4, stone)
        if x % 2 == 0 and not 46 <= x <= 57:
            volume.set((x, 14, 6), trim)
            volume.set((x, 14, 96), trim)
    for z in range(9, 95):
        volume.box(5, 2, z, 4, 12, 1, stone)
        volume.box(95, 2, z, 4, 12, 1, stone)
        if z % 2 == 0:
            volume.set((6, 14, z), trim)
            volume.set((96, 14, z), trim)
    for cx, cz in ((10, 10), (93, 10), (10, 93), (93, 93)):
        volume.fill_cylinder((cx, 2, cz), 5, 18, stone, hollow=True)
        volume.ring((cx, 20, cz), 5, trim, thickness=1)
        volume.fill_dome((cx, 21, cz), 4, "minecraft:dark_oak_stairs")
    # Two open gate passages and decorative arches.
    volume.box(46, 2, 5, 12, 12, 4, "minecraft:air")
    volume.box(46, 2, 95, 12, 12, 4, "minecraft:air")
    volume.arch((46, 2, 9), width=12, height=10, facing="north", value=stone)
    volume.arch((46, 2, 91), width=12, height=10, facing="south", value=stone)
    # Cardinal streets keep the center legible and connect both gates.
    volume.box(49, 2, 9, 6, 1, 86, "minecraft:gravel")
    volume.box(9, 2, 49, 86, 1, 6, "minecraft:gravel")
    locations = (
        (18, 18, "cottage", 0), (64, 18, "townhouse", 90),
        (18, 64, "longhouse", 270), (64, 64, "forest", 180),
    )
    for index, (x, z, style, house_rotation) in enumerate(locations):
        volume.blit(make_house(seed + index * 41, style, "minecraft:plains", house_rotation), (x, 2, z))
    volume.blit(well(), (45, 2, 45))
    # Small market rows occupy the spaces between houses, not the main streets.
    for index, (x, z, color) in enumerate(((28, 42, "red_wool"), (66, 42, "blue_wool"), (28, 58, "green_wool"), (66, 58, "yellow_wool"))):
        volume.box(x, 2, z, 8, 1, 5, "minecraft:oak_planks")
        volume.box(x, 5, z, 8, 1, 5, f"minecraft:{color}")
        for dx in (0, 7):
            volume.box(x + dx, 2, z, 1, 4, 1, "minecraft:oak_log")
        volume.set((x + 3, 3, z + 2), "minecraft:barrel")
    for x, z in ((20, 48), (80, 48), (48, 20), (48, 80)):
        volume.blit(lantern_post(), (x, 2, z))
    volume.set((46, 15, 6), "minecraft:red_banner[rotation=0]")
    volume.set((57, 15, 96), "minecraft:blue_banner[rotation=0]")
    return volume.rotate((rotation // 90) % 4)
