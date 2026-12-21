"""Original walled capital district module for Aeria."""
from __future__ import annotations

from core.builder import BlockVolume
from generators.decor import lantern_post, signpost, statue
from generators.houses import make_house
from landmarks.clock_tower import make_clock_tower
from landmarks.city_gate import make_city_gate


def make_capital(seed: int = 0) -> BlockVolume:
    """Compose a walled capital with four gates and separated city districts.

    The cathedral is intentionally a separate landmark module.  A world build
    places it in the central plaza only after collision and terrain checks.
    """
    volume = BlockVolume((160, 90, 160))
    stone = "minecraft:stone_bricks"
    trim = "minecraft:cobblestone"
    # Local foundation and four curtain-wall strips.
    volume.box(4, 0, 4, 152, 2, 152, trim)
    volume.box(5, 2, 5, 150, 16, 5, stone)
    volume.box(5, 2, 150, 150, 16, 5, stone)
    volume.box(5, 2, 5, 5, 16, 150, stone)
    volume.box(150, 2, 5, 5, 16, 150, stone)
    volume.battlements(5, 18, 5, 150, 5, trim)
    volume.battlements(5, 18, 150, 150, 5, trim)
    volume.battlements(5, 18, 5, 5, 150, trim)
    volume.battlements(150, 18, 5, 5, 150, trim)
    for cx, cz in ((10, 10), (149, 10), (10, 149), (149, 149)):
        volume.fill_cylinder((cx, 2, cz), 7, 23, stone, hollow=True)
        volume.ring((cx, 24, cz), 7, trim, thickness=1)
        volume.fill_dome((cx, 25, cz), 6, "minecraft:dark_oak_stairs")
    # Four gates, rotated to face outward along the cardinal roads.
    volume.blit(make_city_gate(seed, rotation=0), (50, 0, 130))
    volume.blit(make_city_gate(seed + 1, rotation=180), (50, 0, 5))
    volume.blit(make_city_gate(seed + 2, rotation=90), (130, 0, 50))
    volume.blit(make_city_gate(seed + 3, rotation=270), (5, 0, 50))
    # Cardinal avenues and a ring road leave the central clock-tower plaza open.
    volume.box(76, 2, 25, 8, 1, 110, "minecraft:gravel")
    volume.box(25, 2, 76, 110, 1, 8, "minecraft:gravel")
    volume.ring((80, 2, 80), 30, "minecraft:cobblestone", thickness=2)
    # Corner and side districts use different house styles and orientations.
    house_locations = (
        (25, 25, "townhouse", 0), (105, 25, "longhouse", 90),
        (25, 105, "cottage", 270), (105, 105, "fortified", 180),
        (25, 65, "miner", 90), (105, 65, "vineyard", 270),
    )
    for index, (x, z, style, rotation) in enumerate(house_locations):
        volume.blit(make_house(seed + index * 43, style, "minecraft:plains", rotation), (x, 2, z))
    # Central clock tower and a small plaza statue.
    volume.blit(make_clock_tower(seed + 99), (65, 2, 65))
    volume.blit(statue(), (72, 2, 108))
    # Market stalls, tavern sign, guild sign, library shelves, and lamps.
    for x, z, color in ((55, 112, "red_wool"), (70, 116, "blue_wool"), (88, 116, "green_wool")):
        volume.box(x, 2, z, 10, 1, 6, "minecraft:oak_planks")
        volume.box(x, 5, z, 10, 1, 6, f"minecraft:{color}")
        for dx in (0, 9):
            volume.box(x + dx, 2, z, 1, 4, 1, "minecraft:oak_log")
        volume.set((x + 4, 3, z + 2), "minecraft:barrel")
    volume.blit(signpost(), (48, 2, 105))
    volume.blit(signpost(), (108, 2, 105))
    for x, z in ((40, 40), (118, 40), (40, 118), (118, 118), (80, 30), (80, 130)):
        volume.blit(lantern_post(), (x, 2, z))
    volume.box(112, 2, 30, 12, 4, 8, "minecraft:dark_oak_planks", hollow=True)
    for x in range(114, 123, 2):
        volume.box(x, 3, 31, 1, 2, 5, "minecraft:bookshelf")
    return volume
