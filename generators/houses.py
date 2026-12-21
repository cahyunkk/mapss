"""Parameterised original houses for town and village districts."""
from __future__ import annotations

from core.blocks import block
from core.builder import BlockVolume
from core.noise import random_for
from core.palettes import Palette, palette_for


def _turns(rotation: int) -> int:
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    return (rotation // 90) % 4


def make_house(seed: int = 0, style: str = "cottage", biome: str = "minecraft:plains", rotation: int = 0) -> BlockVolume:
    """Build a varied house with foundation, framed windows, roof and interior.

    The local ground/foundation occupies the lowest two layers.  The caller
    should paste the module with a foundation offset into the terrain rather
    than floating the walls at the surface height.
    """
    rng = random_for("house", seed, style, biome)
    zone = "village"
    if style in {"miner", "fortified"}:
        zone = "capital"
    elif style == "forest":
        zone = "forest"
    palette: Palette = palette_for(zone, biome)
    width = int(rng.integers(7, 12))
    depth = int(rng.integers(7, 11))
    height = int(rng.integers(4, 7))
    if style == "longhouse":
        width += 3
        depth += 2
        height = max(4, height - 1)
    elif style == "townhouse":
        height += 1
    x0, z0, floor_y = 3, 3, 2
    volume = BlockVolume((width + 9, height + 14, depth + 9))
    wall = palette.wall[0] if style not in {"miner", "fortified"} else palette.trim[0]
    wood = palette.wood[int(rng.integers(len(palette.wood)))]
    roof = palette.roof[int(rng.integers(len(palette.roof)))]
    # If a palette's roof accent is glass/wool, use a reliable wooden stair
    # for the actual sloped surface and retain the accent as decoration.
    if "stained_glass" in roof or roof.endswith("_wool"):
        roof = "minecraft:dark_oak_stairs" if style != "forest" else "minecraft:spruce_stairs"
    foundation = palette.trim[0]
    volume.box(x0 - 1, 0, z0 - 1, width + 2, 2, depth + 2, foundation)
    volume.box(x0, floor_y, z0, width, 1, depth, palette.floor[0])
    volume.box(x0, floor_y + 1, z0, width, height, depth, wall, hollow=True)
    # Timber framing and corner posts break up plain box silhouettes.
    for xx in (x0, x0 + width - 1):
        for zz in (z0, z0 + depth - 1):
            volume.box(xx, floor_y + 1, zz, 1, height, 1, palette.trim[1 % len(palette.trim)])
    for yy in (floor_y + 2, floor_y + height - 1):
        volume.box(x0, yy, z0, width, 1, 1, wood)
        volume.box(x0, yy, z0 + depth - 1, width, 1, 1, wood)
        volume.box(x0, yy, z0, 1, 1, depth, wood)
        volume.box(x0 + width - 1, yy, z0, 1, 1, depth, wood)
    # A few seeded weathered blocks, never an entirely uniform wall.
    for xx in range(x0 + 1, x0 + width - 1):
        for zz in (z0, z0 + depth - 1):
            if rng.random() < 0.08 and len(palette.wall) > 1:
                volume.set((xx, floor_y + 1 + int(rng.integers(height - 1)), zz), palette.wall[1])
    front_z = z0 + depth - 1
    door_x = x0 + width // 2
    # Clear a real entrance and place a two-block door.
    volume.box(door_x - 1, floor_y + 1, front_z, 3, 3, 1, "minecraft:air")
    door_block = "minecraft:spruce_door" if style in {"forest", "miner"} else "minecraft:oak_door"
    volume.door((door_x, floor_y + 1, front_z), facing="south", value=door_block)
    # Framed windows on all four sides, kept away from the entrance.
    volume.window((x0 + 1, floor_y + 2, front_z), width=2, height=2, facing="south", frame=wood)
    volume.window((x0 + width - 3, floor_y + 2, z0), width=2, height=2, facing="north", frame=wood)
    volume.window((x0, floor_y + 2, z0 + 1), width=2, height=2, facing="west", frame=wood)
    volume.window((x0 + width - 1, floor_y + 2, z0 + depth - 3), width=2, height=2, facing="east", frame=wood)
    roof_y = floor_y + 1 + height
    volume.pitched_roof((x0 - 1, roof_y, z0 - 1), width + 2, depth + 2, roof, ridge_axis="z", overhang=1)
    # Chimney, balcony, interior light, and a small functional furnishing.
    chimney_x = x0 + width - 2
    volume.box(chimney_x, roof_y - 1, z0 + 1, 1, 5, 1, palette.trim[0])
    volume.box(chimney_x - 1, roof_y + 4, z0, 3, 1, 3, palette.trim[0])
    if style in {"townhouse", "cottage", "longhouse"}:
        volume.box(door_x - 2, floor_y + 2, front_z + 1, 5, 1, 2, wood)
        volume.fence_line((door_x - 2, floor_y + 3, front_z + 2), (door_x + 2, floor_y + 3, front_z + 2), "minecraft:oak_fence")
    volume.set((x0 + width // 2, floor_y + 2, z0 + depth // 2), "minecraft:lantern")
    volume.set((x0 + 1, floor_y + 1, z0 + 1), "minecraft:barrel")
    if style in {"townhouse", "fortified"}:
        volume.set((x0 + width - 2, floor_y + 1, z0 + 1), "minecraft:crafting_table")
    else:
        volume.set((x0 + width - 2, floor_y + 1, z0 + 1), "minecraft:chest")
    # Front path and planting make the module feel connected to a road.
    volume.box(door_x, 0, front_z + 1, 1, 1, 3, "minecraft:gravel")
    volume.set((x0 - 1, floor_y + 1, front_z), block("flower_pot"))
    volume.set((x0 + width, floor_y + 1, front_z), "minecraft:lantern")
    if style in {"rancher", "fisher"}:
        volume.box(x0 - 2, 0, z0 - 2, width + 4, 1, depth + 4, "minecraft:oak_fence")
        volume.box(x0 - 1, 1, z0 - 1, width + 2, 1, depth + 2, "minecraft:air")
    if style == "rancher":
        volume.set((x0 + 1, floor_y + 1, z0 + depth - 2), "minecraft:hay_block")
    if style == "vineyard":
        volume.set((x0 + width - 1, floor_y + 2, front_z), "minecraft:green_banner[rotation=0]")
    if style == "fisher":
        volume.set((x0 + 1, floor_y + 2, front_z), "minecraft:blue_banner[rotation=0]")
    return volume.rotate(_turns(rotation))


def house_variants(seed: int = 0, biome: str = "minecraft:plains") -> list[BlockVolume]:
    """Return a deterministic family of distinct house modules."""
    styles = ("cottage", "townhouse", "longhouse", "forest", "miner", "rancher", "fisher", "vineyard")
    return [make_house(seed + index * 101, style, biome, rotation=(index % 4) * 90) for index, style in enumerate(styles)]
