from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.blocks import load_registry, parse_block
from core.builder import BlockVolume
from core.schematic import decode_varints, encode_varint, load_schematic, save_schematic
from tools.validator import validate_schematic


class BuilderSchematicTests(unittest.TestCase):
    def test_varint_boundaries(self) -> None:
        for value in (0, 1, 127, 128, 255, 16384, 2**32 - 1):
            self.assertEqual(decode_varints(encode_varint(value)), [value])

    def test_roundtrip_large_palette(self) -> None:
        names = list(load_registry())[:140]
        volume = BlockVolume((len(names), 1, 1))
        for index, name in enumerate(names):
            volume.set((index, 0, 0), name)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "large.schem"
            save_schematic(volume, path)
            restored = load_schematic(path)
            self.assertEqual(restored.size, volume.size)
            self.assertEqual(list(restored.iter_blocks()), list(volume.iter_blocks()))
            self.assertTrue(validate_schematic(path)["passed"])

    def test_primitives_blit_and_rotation(self) -> None:
        volume = BlockVolume((12, 12, 12))
        volume.box(1, 0, 1, 8, 5, 8, "minecraft:stone_bricks", hollow=True)
        volume.fill_cylinder((6, 0, 6), 2, 3, "minecraft:oak_log")
        volume.stepped_roof((2, 5, 2), 8, 8, "minecraft:dark_oak_stairs", layers=3)
        self.assertGreater(volume.non_air_count(), 20)
        rotated = volume.rotate(1)
        self.assertEqual(rotated.non_air_count(), volume.non_air_count())
        restored = rotated.rotate(3)
        self.assertEqual(list(restored.iter_blocks()), list(volume.iter_blocks()))
        parent = BlockVolume((20, 20, 20))
        parent.blit(rotated, (2, 2, 2))
        self.assertEqual(parent.non_air_count(), rotated.non_air_count())

    def test_compact_window_contains_glass(self) -> None:
        volume = BlockVolume((4, 4, 1))
        volume.window((1, 1, 0), width=2, height=2)
        for x in (1, 2):
            for y in (1, 2):
                self.assertEqual(volume.get((x, y, 0)), "minecraft:glass")

    def test_pitched_roof_fills_each_stepped_layer(self) -> None:
        volume = BlockVolume((9, 8, 5))
        volume.pitched_roof((1, 0, 1), 7, 3, "minecraft:dark_oak_stairs")
        for layer, expected_width in enumerate((7, 5, 3, 1)):
            left = 1 + layer
            for x in range(left, left + expected_width):
                for z in range(1, 4):
                    self.assertNotEqual(volume.get((x, layer, z)), "minecraft:air")

    def test_wall_line_connections_follow_neighbors(self) -> None:
        volume = BlockVolume((5, 2, 3))
        volume.wall_line((1, 0, 1), (3, 0, 1))
        start = parse_block(volume.get((1, 0, 1)))[1]
        middle = parse_block(volume.get((2, 0, 1)))[1]
        end = parse_block(volume.get((3, 0, 1)))[1]
        self.assertEqual(start.get("east"), "low")
        self.assertEqual(start.get("west", "none"), "none")
        self.assertEqual(middle.get("east"), "low")
        self.assertEqual(middle.get("west"), "low")
        self.assertEqual(end.get("west"), "low")
        self.assertEqual(end.get("east", "none"), "none")

    def test_bridge_arch_has_connected_rising_deck(self) -> None:
        volume = BlockVolume((5, 12, 20))
        volume.bridge_arch((2, 4, 2), length=12, width=1, direction="south")
        self.assertNotEqual(volume.get((2, 0, 2)), "minecraft:air")
        self.assertNotEqual(volume.get((2, 3, 2)), "minecraft:air")
        self.assertNotEqual(volume.get((2, 4, 2)), "minecraft:air")
        self.assertNotEqual(volume.get((2, 4, 7)), "minecraft:air")
        self.assertNotEqual(volume.get((2, 5, 7)), "minecraft:air")
        self.assertEqual(volume.get((2, 3, 7)), "minecraft:air")  # open river passage below center
        self.assertNotEqual(volume.get((2, 3, 2)), "minecraft:air")  # bank underside is lower


if __name__ == "__main__":
    unittest.main()
