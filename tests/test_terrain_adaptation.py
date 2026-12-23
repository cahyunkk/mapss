from __future__ import annotations

import json
import unittest

import numpy as np

from analysis.terrain_adaptation import adapt_terrain
from core.config import KingdomConfig
from core.footprint import site_bounds
from core.terrain_adapt import TerrainGrid
from tools.collision_check import check_sites


def make_grid(size: int = 40) -> TerrainGrid:
    heights = np.full((size, size), 10, dtype=np.float32)
    water = np.zeros((size, size), dtype=bool)
    biomes = np.full((size, size), "minecraft:plains", dtype=object)
    trees = np.ones((size, size), dtype=np.float32)
    return TerrainGrid(heights, water, biomes, trees)


def make_site(site_id: str, x: int, z: int, width: int = 8, depth: int = 8) -> dict[str, object]:
    return {
        "id": site_id, "kind": "village", "x": x, "z": z, "rotation": 0,
        "footprint": {"width": width, "depth": depth},
    }


class TerrainAdaptationTests(unittest.TestCase):
    def test_offline_adaptation_preserves_input_and_audits_footprint(self) -> None:
        grid = make_grid()
        # A steep, partly flooded footprint must be raised above its water and
        # flattened without changing the source grid.
        grid.heights[20:28, 20:28] = np.arange(64, dtype=np.float32).reshape(8, 8) % 7 + 8
        grid.water[22, 22] = True
        grid.heights[22, 22] = 12
        before = {name: getattr(grid, name).copy() for name in ("heights", "water", "biomes", "trees", "seen")}
        site = make_site("test-village", 24, 24)
        config = KingdomConfig(kingdom_size=256, margin=0)

        adapted, plan = adapt_terrain(grid, [site], config, flat_margin=1, blend_width=2, border_width=4)

        for name, value in before.items():
            self.assertTrue(np.array_equal(getattr(grid, name), value), name)
        self.assertTrue(plan["original_grid_unchanged"])
        self.assertTrue(plan["protected_terrain_unchanged"])
        self.assertFalse(plan["paste_allowed"])
        self.assertFalse(plan["verification_complete"])
        self.assertEqual(plan["unresolved_sites"], [])
        self.assertGreater(plan["changed_cells"], 0)
        json.dumps(plan)  # The report must be serializable for the CLI artifact.
        bounds = site_bounds(site)
        x0, z0, x1, z1 = bounds
        target = plan["sites"][0]["target_y"]
        self.assertTrue(np.all(adapted.heights[x0:x1, z0:z1] == target))
        self.assertFalse(np.any(adapted.water[x0:x1, z0:z1]))
        # The outer border is protected even when a blend rectangle touches it.
        self.assertEqual(adapted.heights[0, 0], grid.heights[0, 0])
        self.assertEqual(adapted.water[0, 0], grid.water[0, 0])

        terrain = {
            "heights": adapted.heights, "water": adapted.water, "seen": adapted.seen,
            "origin_x": adapted.origin_x, "origin_z": adapted.origin_z,
            "sample_step": adapted.sample_step,
        }
        report = check_sites({"status": "test"}, [site], terrain)
        self.assertTrue(report["checks_passed"], report["errors"])
        self.assertFalse(report["passed"])
        self.assertFalse(report["verification_complete"])

    def test_unseen_and_protected_cells_are_not_silently_adapted(self) -> None:
        grid = make_grid(20)
        grid.heights[3, 3] = np.nan
        grid.seen[3, 3] = False
        site = make_site("border-site", 2, 2, width=4, depth=4)
        config = KingdomConfig(kingdom_size=256, margin=0)

        adapted, plan = adapt_terrain(grid, [site], config, flat_margin=1, blend_width=2, border_width=4)

        self.assertIn("border-site", plan["unresolved_sites"])
        self.assertFalse(plan["sites"][0]["fully_adapted_offline"])
        self.assertTrue(np.isnan(adapted.heights[3, 3]))
        self.assertFalse(adapted.seen[3, 3])
        # x/z < 4 is the protected border for this test configuration.
        self.assertEqual(adapted.heights[0, 0], grid.heights[0, 0])
        self.assertEqual(adapted.heights[1, 1], grid.heights[1, 1])
        self.assertTrue(plan["protected_terrain_unchanged"])

    def test_nearby_sites_share_a_safe_component_target(self) -> None:
        grid = make_grid(60)
        first = make_site("first", 20, 20)
        second = make_site("second", 32, 20)
        grid.heights[16:28, 16:28] = 20
        grid.heights[28:40, 16:28] = 30
        config = KingdomConfig(kingdom_size=256, margin=0)

        adapted, plan = adapt_terrain(grid, [first, second], config, flat_margin=1, blend_width=2)

        self.assertEqual(len(plan["components"]), 1)
        self.assertEqual(set(plan["components"][0]["site_ids"]), {"first", "second"})
        target = plan["components"][0]["target_y"]
        for site in (first, second):
            x0, z0, x1, z1 = site_bounds(site)
            self.assertTrue(np.all(adapted.heights[x0:x1, z0:z1] == target))
        self.assertEqual(plan["unresolved_sites"], [])


if __name__ == "__main__":
    unittest.main()
