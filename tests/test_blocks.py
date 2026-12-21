from __future__ import annotations

import unittest

from core.blocks import block, face_block, parse_block, rotate_block, validate_block


class BlockStateTests(unittest.TestCase):
    def test_format_and_parse(self) -> None:
        value = block("oak_stairs", shape="straight", facing="north", half="bottom")
        self.assertEqual(value, "minecraft:oak_stairs[facing=north,half=bottom,shape=straight]")
        self.assertEqual(parse_block(value)[0], "minecraft:oak_stairs")

    def test_rotation(self) -> None:
        self.assertIn("facing=east", rotate_block(block("oak_stairs", facing="north"), 1))
        self.assertIn("axis=z", rotate_block(block("oak_log", axis="x"), 1))

    def test_plain_stairs_get_requested_facing(self) -> None:
        self.assertIn("facing=south", face_block("minecraft:cobblestone_stairs", "south"))

    def test_registry_rejects_item_and_wrong_wall_property(self) -> None:
        self.assertTrue(validate_block("minecraft:bucket"))
        self.assertTrue(validate_block("minecraft:glow_berries"))
        self.assertTrue(validate_block("minecraft:cobblestone_wall[wall_north=true]"))
        self.assertEqual(validate_block("minecraft:cobblestone_wall[north=low,up=false]"), [])


if __name__ == "__main__":
    unittest.main()
