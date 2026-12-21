from __future__ import annotations

import math
import unittest

import numpy as np

from analysis.analyze_world import coarsen_grid
from analysis.demo import make_demo_grid
from analysis.roads import astar_path, find_bridges, route_network
from analysis.site_selection import SiteSelector, select_sites, site_radius
from core.config import KingdomConfig
from core.footprint import footprint_radius
from core.module_catalog import SITE_MODULE_IDS, module_size, site_footprint
from core.terrain_adapt import TerrainEditor, TerrainGrid, protected_border_mask
from tools.collision_check import check_sites


class AnalysisTests(unittest.TestCase):
    def test_demo_sites_roads_and_collision(self) -> None:
        grid, config = make_demo_grid(256, 4)
        selection = select_sites(grid, config, status="demo_only_test")
        roads = route_network(grid, selection.sites, config)
        self.assertTrue(selection.sites)
        self.assertTrue(roads)
        terrain = {
            "heights": grid.heights, "water": grid.water, "seen": grid.seen,
            "origin_x": grid.origin_x, "origin_z": grid.origin_z, "sample_step": grid.sample_step,
        }
        report = check_sites(selection.to_dict(config), [site.to_dict() for site in selection.sites], terrain)
        self.assertTrue(report["checks_passed"], report["errors"])
        self.assertFalse(report["passed"])  # vanilla structure verification is still pending
        self.assertFalse(report["verification_complete"])
        self.assertTrue(report["pending"])
        for site in selection.sites:
            cell = grid.world_to_grid(site.x, site.z)
            self.assertIsNotNone(cell)
            self.assertFalse(grid.water[cell])

    def test_terrain_editor_preserves_protected_border(self) -> None:
        shape = (12, 12)
        grid = TerrainGrid(
            np.full(shape, 10, dtype=np.float32), np.zeros(shape, dtype=bool),
            np.full(shape, "minecraft:plains", dtype=object), np.ones(shape, dtype=np.float32),
        )
        protected = protected_border_mask(grid, 0, 12, 0, 12, width=2)
        editor = TerrainEditor(grid, protected=protected)
        editor.clear_site((6, 6), 3)
        editor.foundation((6, 6), 2, target_height=20, blend=2)
        editor.assert_protected_unchanged()
        self.assertTrue(np.array_equal(editor.original.heights, grid.heights))
        self.assertEqual(editor.working.heights[6, 6], 20)

    def test_astar_stays_inside_grid(self) -> None:
        heights = np.full((3, 3), 10, dtype=np.float32)
        grid = TerrainGrid(
            heights, np.zeros((3, 3), dtype=bool),
            np.full((3, 3), "minecraft:plains", dtype=object), np.zeros((3, 3)),
        )
        path = astar_path(grid, (0, 0), (2, 2), allow_water=False)
        for point in path:
            self.assertIsNotNone(grid.world_to_grid(*point))
        for first, second in zip(path, path[1:]):
            self.assertEqual(max(abs(first[0] - second[0]), abs(first[1] - second[1])), 1)

    def test_bridges_include_dry_banks_and_handle_duplicates(self) -> None:
        shape = (7, 1)
        water = np.array([[False], [True], [True], [False], [True], [False], [False]])
        grid = TerrainGrid(
            np.full(shape, 10, dtype=np.float32), water,
            np.full(shape, "minecraft:plains", dtype=object), np.zeros(shape),
        )
        points = [(0, 0), (1, 0), (1, 0), (3, 0), (4, 0), (5, 0), (6, 0)]
        bridges = find_bridges(grid, points)
        self.assertEqual(bridges[0].start, (0, 0))
        self.assertEqual(bridges[0].end, (3, 0))
        self.assertEqual(bridges[1].start, (3, 0))
        self.assertEqual(bridges[1].end, (5, 0))

    def test_site_radii_cover_exported_footprints(self) -> None:
        for kind, module_ids in SITE_MODULE_IDS.items():
            for index, module in enumerate(module_ids):
                width, _height, depth = module_size(module)
                self.assertEqual(site_footprint(kind, index), (width, depth))
                required = footprint_radius(width, depth)
                with self.subTest(kind=kind, module=module, required=required):
                    self.assertGreaterEqual(site_radius(kind), required)
        # Cathedral is 78×114: its corners, not just its 57-block half-length,
        # determine the conservative circular fallback radius.
        self.assertEqual(site_radius("cathedral"), 70)

    def test_footprint_guard_checks_border_and_sampled_terrain(self) -> None:
        shape = (16, 16)
        grid = TerrainGrid(
            np.full(shape, 64, dtype=np.float32), np.zeros(shape, dtype=bool),
            np.full(shape, "minecraft:plains", dtype=object), np.zeros(shape),
            origin_x=32, origin_z=32, sample_step=4,
        )
        selector = SiteSelector(grid, KingdomConfig(kingdom_size=256, margin=32))
        self.assertTrue(selector._footprint_allowed(64, 64, 16, 16, 0))
        # Half-open bounds: 32..48 is allowed; 28..44 crosses the border.
        self.assertTrue(selector._footprint_allowed(40, 64, 16, 16, 0))
        self.assertFalse(selector._footprint_allowed(36, 64, 16, 16, 0))
        grid.seen[8, 9] = False  # (64, 68), inside the 64,64 footprint
        self.assertFalse(selector._footprint_allowed(64, 64, 16, 16, 0))
        grid.seen[8, 9] = True
        grid.heights[8, 9] = np.nan
        self.assertFalse(selector._footprint_allowed(64, 64, 16, 16, 0))
        grid.heights[8, 9] = 100
        selector = SiteSelector(grid, KingdomConfig(kingdom_size=256, margin=32))
        self.assertFalse(selector._footprint_allowed(64, 64, 16, 16, 0, kind="village"))
        self.assertTrue(selector._footprint_allowed(64, 64, 16, 16, 0, kind="watchtower"))

    def test_coarsen_grid_preserves_world_coordinates(self) -> None:
        grid = TerrainGrid(
            np.arange(64, dtype=np.float32).reshape(8, 8), np.zeros((8, 8), dtype=bool),
            np.full((8, 8), "minecraft:plains", dtype=object), np.zeros((8, 8)),
            origin_x=10, origin_z=20, sample_step=1,
        )
        coarse = coarsen_grid(grid, 4)
        self.assertEqual(coarse.shape, (2, 2))
        self.assertEqual(coarse.sample_step, 4)
        self.assertEqual((coarse.origin_x, coarse.origin_z), (10, 20))
        self.assertEqual(float(coarse.heights[1, 1]), float(grid.heights[4, 4]))

    def test_config_rejects_wrong_data_version(self) -> None:
        with self.assertRaises(ValueError):
            KingdomConfig(data_version=3955)


if __name__ == "__main__":
    unittest.main()
