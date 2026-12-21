"""Original gothic cathedral and bell-tower landmark for Aeria."""
from __future__ import annotations

from core.builder import BlockVolume


def make_cathedral(seed: int = 0, rotation: int = 0) -> BlockVolume:
    """Build a gothic nave, buttresses, rose window, bell tower and plaza."""
    if rotation % 90:
        raise ValueError("rotation must be a multiple of 90 degrees")
    volume = BlockVolume((78, 84, 114))
    stone = "minecraft:stone_bricks"
    old = "minecraft:cracked_stone_bricks"
    trim = "minecraft:chiseled_stone_bricks"
    glass = "minecraft:purple_stained_glass"
    # Local foundation and plaza are deliberately separate from natural terrain.
    volume.box(7, 0, 7, 64, 2, 100, "minecraft:cobblestone")
    volume.box(10, 2, 92, 58, 1, 18, "minecraft:stone_bricks")
    # Nave and side aisles.
    volume.box(18, 2, 24, 42, 23, 70, stone, hollow=True)
    volume.box(10, 2, 30, 8, 15, 58, old, hollow=True)
    volume.box(60, 2, 30, 8, 15, 58, old, hollow=True)
    # Repeated buttresses and tall framed windows create a strong gothic rhythm.
    for z in range(30, 91, 8):
        for x in (8, 68):
            volume.box(x, 2, z, 2, 20, 2, trim)
            volume.box(x - (1 if x == 8 else 0), 18, z, 3, 2, 2, trim)
        for x in (17, 60):
            volume.box(x, 7, z, 1, 10, 3, "minecraft:air")
            volume.box(x, 7, z, 1, 10, 1, glass)
            volume.box(x, 7, z + 2, 1, 10, 1, "minecraft:iron_bars")
    # Stepped nave roof and a raised central ridge.
    volume.stepped_roof((14, 25, 22), 50, 74, "minecraft:dark_oak_stairs", layers=10, ridge_axis="z", overhang=2)
    volume.box(38, 35, 24, 2, 2, 70, trim)
    # Front facade with a large open portal and a rose window.
    volume.box(15, 2, 91, 48, 25, 3, stone, hollow=True)
    volume.box(31, 2, 93, 16, 15, 2, "minecraft:air")
    volume.arch((29, 2, 94), width=20, height=17, facing="south", value=trim)
    volume.ring((39, 25, 94), 7, trim, thickness=2, axis="z")
    volume.ring((39, 25, 94), 5, glass, thickness=2, axis="z")
    for dx, dz in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)):
        volume.set((39 + dx, 25 + dz, 94), "minecraft:blue_stained_glass")
    # Bell tower at the front-right, with open belfry and a tall spire.
    volume.box(53, 2, 72, 18, 2, 18, trim)
    volume.box(55, 4, 74, 14, 48, 14, stone, hollow=True)
    for x in (55, 68):
        for z in (74, 87):
            volume.box(x, 4, z, 1, 51, 1, trim)
    for level in (15, 25, 35):
        volume.box(61, level, 87, 3, 6, 1, "minecraft:air")
        volume.box(61, level, 87, 1, 6, 1, glass)
        volume.box(63, level, 87, 1, 6, 1, "minecraft:iron_bars")
    # Belfry openings on all four sides and a visible bell.
    volume.box(58, 43, 87, 8, 7, 2, "minecraft:air")
    volume.box(58, 43, 74, 8, 7, 2, "minecraft:air")
    volume.box(55, 43, 77, 2, 7, 8, "minecraft:air")
    volume.box(68, 43, 77, 2, 7, 8, "minecraft:air")
    volume.set((62, 45, 81), "minecraft:bell")
    volume.box(53, 51, 72, 18, 2, 18, trim)
    volume.fill_dome((62, 53, 81), 9, "minecraft:dark_oak_stairs")
    # A broad stepped spire reads as Gothic architecture rather than a thin
    # antenna; each layer is supported by the layer below it.
    for level in range(16):
        radius = max(1, 8 - level // 2)
        volume.fill_cylinder((62, 60 + level, 81), radius, 1, "minecraft:dark_oak_stairs")
    volume.ring((62, 65, 81), 5, trim, thickness=1)
    volume.set((62, 77, 81), "minecraft:gold_block")
    # Interior altar, pews, and lanterns remain simple and functional.
    volume.box(34, 3, 29, 10, 2, 5, "minecraft:gold_block")
    volume.box(37, 5, 28, 4, 4, 2, "minecraft:white_stained_glass")
    for z in range(40, 82, 6):
        for x in (24, 48):
            volume.box(x, 3, z, 5, 2, 2, "minecraft:oak_planks")
    for x, z in ((23, 35), (54, 35), (23, 75), (54, 75)):
        volume.set((x, 8, z), "minecraft:lantern")
    # Plaza statue and original flower beds.
    from generators.decor import statue
    volume.blit(statue(), (31, 2, 98))
    for x in (18, 57):
        volume.box(x, 3, 101, 4, 1, 4, "minecraft:dirt")
        volume.set((x + 1, 4, 103), "minecraft:poppy")
    return volume.rotate((rotation // 90) % 4)
