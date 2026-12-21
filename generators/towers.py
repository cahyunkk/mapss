"""Watchtowers and large original windmill modules."""
from __future__ import annotations

from core.builder import BlockVolume
from core.noise import random_for
from core.palettes import palette_for


def _rotation_turns(rotation: int) -> int:
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    return (rotation // 90) % 4


def make_watchtower(seed: int = 0, height: int = 13, biome: str = "minecraft:plains", rotation: int = 0) -> BlockVolume:
    """Build a stone watchtower with a braced base, lookout and beacon."""
    if height < 7:
        raise ValueError("watchtower height must be at least 7")
    rng = random_for("watchtower", seed, height, biome)
    palette = palette_for("capital" if seed % 3 == 0 else "village", biome)
    width = 9
    volume = BlockVolume((15, height + 12, 15))
    x = z = 3
    wall = palette.wall[0]
    trim = palette.trim[0]
    volume.box(x - 1, 0, z - 1, width + 2, 2, width + 2, trim)
    volume.box(x, 2, z, width, height, width, wall, hollow=True)
    for xx in (x, x + width - 1):
        for zz in (z, z + width - 1):
            volume.box(xx, 2, zz, 1, height, 1, trim)
    # Arrow slits and a door at the base.
    for level in range(5, height - 2, 3):
        volume.set((x + width // 2, level, z + width - 1), "minecraft:air")
        volume.set((x + width // 2, level + 1, z + width - 1), "minecraft:iron_bars")
        volume.set((x, level, z + width // 2), "minecraft:air")
        volume.set((x, level + 1, z + width // 2), "minecraft:iron_bars")
    volume.box(x + width // 2 - 1, 2, z + width - 1, 3, 3, 1, "minecraft:air")
    volume.door((x + width // 2, 2, z + width - 1), facing="south", value="minecraft:oak_door")
    # lookout floor, parapet, and alternating merlons
    volume.box(x + 1, 2 + height - 3, z + 1, width - 2, 1, width - 2, trim)
    volume.battlements(x, 2 + height - 2, z, width, width, trim)
    volume.box(x + 2, 2 + height - 1, z + 2, width - 4, 3, width - 4, wall, hollow=True)
    volume.pitched_roof((x - 1, 2 + height + 2, z - 1), width + 2, width + 2, "minecraft:dark_oak_stairs", ridge_axis="z")
    volume.set((x + width // 2, 2 + height - 1, z + width // 2), "minecraft:lantern")
    volume.set((x + width // 2, 2 + height + 1, z + width // 2), "minecraft:redstone_lamp")
    # A small exterior stair suggests access without requiring a terrain edit.
    volume.stairs((x + width + 1, 0, z + width - 1), "north", min(6, height - 2), "minecraft:cobblestone_stairs")
    if rng.random() < 0.5:
        volume.set((x + width - 1, 2 + height - 1, z), "minecraft:red_banner[rotation=0]")
    return volume.rotate(_rotation_turns(rotation))


def make_windmill(seed: int = 0, scale: int = 1, rotation: int = 0) -> BlockVolume:
    """Build a large windmill with a tapered tower and four canvas sails."""
    if scale not in {1, 2}:
        raise ValueError("scale must be 1 or 2")
    rng = random_for("windmill", seed, scale)
    size = 35 if scale == 1 else 45
    height = 19 if scale == 1 else 25
    # The explicit dimensions keep the sails inside the schematic.  Local y=0
    # is the foundation base; the tower rises from y=2.
    volume = BlockVolume((size, height + 18, size))
    center = size // 2
    volume.box(center - 5, 0, center - 5, 11, 2, 11, "minecraft:cobblestone")
    volume.fill_cylinder((center, 2, center), 5 if scale == 1 else 6, height, "minecraft:stone_bricks", hollow=True)
    volume.fill_cylinder((center, 2, center), 4 if scale == 1 else 5, height, "minecraft:air")
    for level in range(5, height, 4):
        volume.ring((center, 2 + level, center), 5 if scale == 1 else 6, "minecraft:oak_log", thickness=1)
    # Door and windows face south (+Z).
    volume.box(center - 1, 2, center + 4, 3, 3, 2, "minecraft:air")
    volume.door((center, 2, center + 5), facing="south", value="minecraft:oak_door")
    for level in (7, 12, 16):
        volume.set((center, 2 + level, center + 5), "minecraft:glass")
    volume.fill_dome((center, 2 + height, center), 6 if scale == 1 else 7, "minecraft:dark_oak_stairs")
    # Hub and four sails in the X/Y plane at the front of the tower.
    hub_y = 2 + height - 3
    hub_z = center + 7
    volume.set((center, hub_y, hub_z), "minecraft:iron_block")
    sail_length = 12 if scale == 1 else 16
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        end = (center + dx * sail_length, hub_y + dy * sail_length, hub_z)
        volume.line3d((center, hub_y, hub_z), end, "minecraft:oak_log", thickness=1)
        # Canvas panels are offset from the wooden spar, leaving an open frame.
        for step in range(3, sail_length - 1, 2):
            px = center + dx * step
            py = hub_y + dy * step
            for side in (-1, 1):
                qx = px + (side if dx == 0 else 0)
                qy = py + (side if dy == 0 else 0)
                if 0 <= qx < size and 0 <= qy < volume.size[1]:
                    volume.set((qx, qy, hub_z), "minecraft:white_wool")
    # Base fence and a small millstone decoration.
    volume.ring((center, 1, center), 8, "minecraft:oak_fence", thickness=1)
    volume.set((center - 7, 1, center + 5), "minecraft:stone")
    return volume.rotate(_rotation_turns(rotation))
