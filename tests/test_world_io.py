from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
from nbtlib import Compound, Double, Int, String

from analysis.analyze_world import analyze_world
from core.config import KingdomConfig
from core.world_io import RegionFile, analyze_chunk, decode_packed_indices, world_border_state
from tests.world_fixtures import make_chunk, pack, write_fixture_world
from tools.validator import validate_world


class WorldIOTests(unittest.TestCase):
    def test_non_crossing_packed_indices(self) -> None:
        values = [index % 32 for index in range(100)]
        decoded = decode_packed_indices(pack(values, 5), len(values), 5)
        self.assertEqual(decoded.tolist(), values)
        for bits in (1, 4, 5, 9, 16):
            values = [(index * 7 + 3) % (1 << bits) for index in range(137)]
            packed = pack(values, bits)
            longs = np.asarray(packed, dtype=np.int64).astype(np.uint64)
            per_long = 64 // bits
            mask = np.uint64((1 << bits) - 1)
            expected = [
                int((longs[index // per_long] >> np.uint64((index % per_long) * bits)) & mask)
                for index in range(len(values))
            ]
            with self.subTest(bits=bits):
                self.assertEqual(decode_packed_indices(packed, len(values), bits).tolist(), expected)

    def test_chunk_analysis(self) -> None:
        result = analyze_chunk(make_chunk())
        self.assertEqual(float(result.heights[0, 0]), 48.0)
        self.assertTrue(result.water[1, 1])
        self.assertGreater(result.tree_density[2, 2], 0)
        self.assertEqual(result.biomes[0, 0], "minecraft:plains")

    def test_region_and_world_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            world = write_fixture_world(Path(temporary))
            region = RegionFile(world / "region" / "r.0.0.mca")
            self.assertEqual(len(list(region.iter_chunks())), 1)
            report = validate_world(world)
            self.assertTrue(report["passed"], report["errors"])
            self.assertEqual(report["chunks_read"], 1)
            fast_report = validate_world(world, detailed=False)
            self.assertTrue(fast_report["passed"], fast_report["errors"])
            self.assertEqual(fast_report["chunks_read"], 1)
            self.assertFalse(fast_report["detailed_block_decoding"])

    def test_bounded_world_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            world = write_fixture_world(Path(temporary))
            config = KingdomConfig(kingdom_size=256, margin=0)
            grid, metrics = analyze_world(world, config, sample_step=16)
            self.assertEqual(metrics["chunks_read"], 1)
            self.assertTrue(grid.seen[0, 0])
            self.assertEqual(float(grid.heights[0, 0]), 48.0)
            self.assertGreater(metrics["unseen_fraction"], 0.9)
            self.assertEqual(grid.origin_x, 0)
            self.assertEqual(grid.origin_z, 0)

    def test_partial_chunks_are_not_terrain(self) -> None:
        full = make_chunk()
        partial = make_chunk()
        partial["xPos"] = Int(1)
        partial["Status"] = String("minecraft:carvers")
        del partial["status"]
        with tempfile.TemporaryDirectory() as temporary:
            world = write_fixture_world(Path(temporary), [full, partial])
            config = KingdomConfig(kingdom_size=256, margin=0)
            grid, metrics = analyze_world(world, config, sample_step=16)
            self.assertEqual(metrics["chunks_read"], 1)
            self.assertEqual(metrics["chunk_entries_read"], 2)
            self.assertEqual(metrics["partial_chunks_skipped"], 1)
            self.assertEqual(metrics["chunk_statuses"]["minecraft:carvers"], 1)
            self.assertTrue(grid.seen[0, 0])
            self.assertFalse(grid.seen[1, 0])
            self.assertTrue(np.isnan(grid.heights[1, 0]))
            report = validate_world(world)
            self.assertTrue(report["passed"], report["errors"])
            self.assertEqual(report["full_chunks"], 1)
            self.assertEqual(report["partial_chunks"], 1)

    def test_world_border_default_and_custom(self) -> None:
        level = Compound({
            "BorderCenterX": Double(0.0), "BorderCenterZ": Double(0.0),
            "BorderSize": Double(59_999_968.0),
        })
        self.assertEqual(world_border_state(level)["status"], "default")
        level["BorderSize"] = Double(1000.0)
        state = world_border_state(level)
        self.assertEqual(state["status"], "custom")
        self.assertTrue(state["custom"])
        self.assertEqual(state["non_default"], ["BorderSize"])


if __name__ == "__main__":
    unittest.main()
