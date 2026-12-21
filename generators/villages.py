"""Composite village layouts with distinct original character rules."""
from __future__ import annotations

import math

from core.builder import BlockVolume
from core.noise import random_for
from generators.houses import make_house
from generators.trees import make_tree


CHARACTERS = ("farm", "fisher", "vineyard", "miner", "rancher", "forest")


def make_village(seed: int = 0, character: str = "farm", house_count: int = 8, biome: str = "minecraft:plains") -> BlockVolume:
    """Compose a non-overlapping village on a spaced house grid.

    The composite is a design module, not a claim about a real site.  A world
    build must still clear and adapt the selected terrain before pasting it.
    """
    if character not in CHARACTERS:
        raise ValueError(f"character must be one of {CHARACTERS}")
    if house_count < 3:
        raise ValueError("a village needs at least three houses")
    rng = random_for("village", seed, character, house_count, biome)
    columns = math.ceil(math.sqrt(house_count))
    rows = math.ceil(house_count / columns)
    spacing = 31
    width = columns * spacing + 10
    depth = rows * spacing + 10
    volume = BlockVolume((width, 46, depth))
    # A central cross of paths is laid first; houses overwrite only their own
    # footprints, leaving the routes between them intact.
    volume.box(3, 0, depth // 2, width - 6, 1, 5, "minecraft:gravel")
    volume.box(width // 2, 0, 3, 5, 1, depth - 6, "minecraft:gravel")
    styles = {
        "farm": ("cottage", "longhouse", "rancher"),
        "fisher": ("fisher", "cottage", "longhouse"),
        "vineyard": ("vineyard", "cottage", "townhouse"),
        "miner": ("miner", "fortified", "longhouse"),
        "rancher": ("rancher", "cottage", "longhouse"),
        "forest": ("forest", "cottage", "longhouse"),
    }[character]
    for index in range(house_count):
        row, column = divmod(index, columns)
        style = styles[index % len(styles)]
        house = make_house(seed + index * 37, style, biome, rotation=((index + seed) % 4) * 90)
        volume.blit(house, (5 + column * spacing, 0, 5 + row * spacing))
    # Character-specific landmarks around the edges of the layout.
    if character == "fisher":
        volume.box(4, 0, 0, width - 8, 1, 3, "minecraft:water")
        volume.box(width // 2 - 2, 1, 2, 5, 1, 7, "minecraft:oak_planks")
        for x in range(width // 2 - 2, width // 2 + 3):
            volume.set((x, 0, 8), "minecraft:oak_log")
        volume.set((width // 2, 2, 5), "minecraft:blue_banner[rotation=0]")
    elif character == "farm":
        for row in range(4):
            volume.box(5, 1, depth - 8 - row * 2, width - 10, 1, 1, "minecraft:dirt")
            for x in range(7, width - 7, 3):
                volume.set((x, 2, depth - 8 - row * 2), "minecraft:wheat")
        volume.set((width - 7, 2, depth - 7), "minecraft:hay_block")
    elif character == "vineyard":
        for row in range(4):
            z = depth - 8 - row * 3
            volume.box(5, 1, z, width - 10, 1, 1, "minecraft:dirt")
            volume.fence_line((6, 2, z), (width - 7, 2, z), "minecraft:oak_fence")
            for x in range(8, width - 8, 4):
                volume.set((x, 3, z), "minecraft:vine")
    elif character == "miner":
        volume.arch((5, 1, depth - 8), width=7, height=6, facing="south", value="minecraft:cobblestone")
        volume.box(7, 1, depth - 7, 3, 4, 3, "minecraft:air")
        volume.set((6, 3, depth - 6), "minecraft:lantern")
        volume.set((width - 7, 2, depth - 7), "minecraft:iron_ore")
    elif character == "rancher":
        volume.box(5, 1, depth - 8, width - 10, 1, 5, "minecraft:hay_block")
        volume.fence_line((5, 2, depth - 9), (width - 6, 2, depth - 9), "minecraft:oak_fence")
    elif character == "forest":
        for x, z in ((4, 4), (width - 5, 4), (4, depth - 5), (width - 5, depth - 5)):
            tree = make_tree(seed + x + z, giant=False)
            volume.blit(tree, (x - 5, 0, z - 5), clip=True)
    # A well-like stone ring and lantern provide a readable village center.
    cx, cz = width // 2, depth // 2
    volume.ring((cx, 1, cz), 3, "minecraft:cobblestone", thickness=1)
    volume.set((cx, 2, cz), "minecraft:lantern")
    return volume


def village_variants(seed: int = 0, biome: str = "minecraft:plains") -> list[BlockVolume]:
    return [make_village(seed + index * 113, character, 6 + index % 3, biome) for index, character in enumerate(CHARACTERS)]
