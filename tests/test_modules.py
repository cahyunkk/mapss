from __future__ import annotations

import unittest

from core.blocks import validate_blocks
from core.builder import BlockVolume
from generators.houses import house_variants
from generators.villages import village_variants
from landmarks.ruins import make_ruins
from landmarks.stone_bridge import make_stone_bridge
from tools.build_schematics import _specs


class ModuleSmokeTests(unittest.TestCase):
    def assert_valid_volume(self, volume: BlockVolume) -> None:
        self.assertGreater(volume.non_air_count(), 0)
        self.assertIsNotNone(volume.bounding_box())
        errors = validate_blocks(volume.palette)
        self.assertEqual(errors, {})

    def test_all_exported_modules(self) -> None:
        specs = _specs()
        self.assertEqual(len(specs), 32)
        for spec in specs:
            with self.subTest(module=spec.id):
                self.assert_valid_volume(spec.factory())

    def test_all_generator_variants(self) -> None:
        for volume in house_variants():
            with self.subTest(kind="house", size=volume.size):
                self.assert_valid_volume(volume)
        for volume in village_variants():
            with self.subTest(kind="village", size=volume.size):
                self.assert_valid_volume(volume)

    def test_ruins_have_an_open_connected_stairwell(self) -> None:
        volume = make_ruins()
        # The top step meets the courtyard; each following step descends one
        # block, and the dungeon floor is directly below the bottom step.
        for index in range(9):
            coordinate = (25, 9 - index, 32 - index)
            self.assertNotEqual(volume.get(coordinate), "minecraft:air")
        self.assertNotEqual(volume.get((25, 0, 24)), "minecraft:air")
        self.assertNotEqual(volume.get((23, 5, 28)), "minecraft:air")
        self.assertNotEqual(volume.get((27, 5, 28)), "minecraft:air")

    def test_bridge_end_piers_reach_foundation(self) -> None:
        volume = make_stone_bridge()
        for x in (3, 13):
            for y in range(13):
                self.assertNotEqual(volume.get((x, y, 4)), "minecraft:air")


if __name__ == "__main__":
    unittest.main()
