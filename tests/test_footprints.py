from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.footprint import (
    bounds_overlap, footprint_bounds, footprint_radius, rotated_size, site_bounds,
)
from core.module_catalog import module_size
from tools.collision_check import check_sites
from tools.placement_plan import make_plan


def site(
    site_id: str, x: int, z: int, rotation: int, width: int, depth: int, radius: int = 58,
) -> dict[str, object]:
    return {
        "id": site_id, "kind": "cathedral", "x": x, "z": z, "y": 50,
        "radius": radius, "rotation": rotation,
        "footprint": {"width": width, "depth": depth},
    }


class FootprintTests(unittest.TestCase):
    def test_cathedral_circumradius_covers_all_rotated_corners(self) -> None:
        width, height, depth = module_size("cathedral_aeria")
        self.assertEqual((width, height, depth), (78, 84, 114))
        radius = footprint_radius(width, depth)
        self.assertEqual(radius, 70)
        for rotation in (0, 90, 180, 270):
            with self.subTest(rotation=rotation):
                min_x, min_z, max_x, max_z = footprint_bounds(1000, 2000, width, depth, rotation)
                for x in (min_x, max_x):
                    for z in (min_z, max_z):
                        self.assertLessEqual(math.hypot(x - 1000, z - 2000), radius)

    def test_rotation_swaps_dimensions_and_edge_touch_is_not_overlap(self) -> None:
        self.assertEqual(rotated_size(78, 114, 90), (114, 78))
        self.assertEqual(footprint_bounds(100, 200, 78, 114, 0), (61, 143, 139, 257))
        self.assertEqual(footprint_bounds(100, 200, 78, 114, 90), (43, 161, 157, 239))
        self.assertFalse(bounds_overlap((0, 0, 10, 10), (10, 0, 20, 10)))
        self.assertTrue(bounds_overlap((0, 0, 10, 10), (9, 0, 20, 10)))

    def test_collision_uses_exact_rotated_rectangles(self) -> None:
        # These rectangles are separated in X after the second rotates 90°.
        # The old 58+58 isotropic test would incorrectly report an overlap.
        sites = [site("a", 0, 0, 0, 78, 114), site("b", 100, 0, 90, 78, 114)]
        report = check_sites({"status": "demo_only_test"}, sites)
        self.assertTrue(report["checks_passed"], report["errors"])
        self.assertEqual(report["overlaps"], [])
        self.assertEqual(report["footprint_method"], "exact_rotated_rectangles")
        sites[1]["x"] = 90
        report = check_sites({"status": "demo_only_test"}, sites)
        self.assertFalse(report["checks_passed"])
        self.assertEqual(len(report["overlaps"]), 1)

    def test_legacy_radius_fallback_keeps_touching_semantics(self) -> None:
        first = {"id": "old-a", "x": 0, "z": 0, "radius": 10}
        second = {"id": "old-b", "x": 20, "z": 0, "radius": 10}
        report = check_sites({"status": "old"}, [first, second])
        self.assertTrue(report["checks_passed"])
        self.assertEqual(report["footprint_method"], "conservative_radius_fallback")
        self.assertEqual(report["footprint_fallback_sites"], ["old-a", "old-b"])
        second["x"] = 19
        report = check_sites({"status": "old"}, [first, second])
        self.assertFalse(report["checks_passed"])
        self.assertEqual(len(report["overlaps"]), 1)

    def test_sampled_footprint_terrain_checks(self) -> None:
        shape = (8, 8)
        terrain = {
            "heights": np.full(shape, 64, dtype=np.float32),
            "water": np.zeros(shape, dtype=bool),
            "seen": np.ones(shape, dtype=bool),
            "origin_x": np.asarray(0), "origin_z": np.asarray(0),
            "sample_step": np.asarray(4),
        }
        sites = [site("sampled", 16, 16, 0, 8, 8)]
        report = check_sites({"status": "demo_only_test"}, sites, terrain)
        self.assertTrue(report["checks_passed"], report["errors"])
        self.assertEqual(report["terrain_check_scope"], "sampled_footprints")
        terrain["seen"][3, 3] = False
        report = check_sites({"status": "demo_only_test"}, sites, terrain)
        self.assertFalse(report["checks_passed"])
        self.assertTrue(any("unseen" in error for error in report["errors"]))
        terrain["seen"][3, 3] = True
        terrain["water"][3, 4] = True  # inside footprint, away from its center
        report = check_sites({"status": "demo_only_test"}, sites, terrain)
        self.assertTrue(report["checks_passed"], report["errors"])
        self.assertEqual(report["sampled_water_sites"], ["sampled"])
        terrain["water"][4, 4] = True
        report = check_sites({"status": "demo_only_test"}, sites, terrain)
        self.assertFalse(report["checks_passed"])
        outside = check_sites(
            {"status": "demo_only_test"}, [site("outside", 0, 0, 0, 8, 8)], terrain,
        )
        self.assertFalse(outside["checks_passed"])
        self.assertTrue(any("outside sampled terrain grid" in error for error in outside["errors"]))

    def test_placement_uses_rotated_lower_origin_and_checks_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = {
                "modules": [{"id": "cathedral_aeria", "size_xyz": [78, 84, 114]}],
            }
            sites = {
                "status": "demo_only_test",
                "sites": [site("cathedral", 100, 200, 90, 78, 114)],
            }
            manifest_path = root / "manifest.json"
            sites_path = root / "sites.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            sites_path.write_text(json.dumps(sites), encoding="utf-8")
            plan = make_plan(sites_path, manifest_path)
            self.assertEqual(len(plan["placements"]), 1)
            placement = plan["placements"][0]
            self.assertEqual(placement["paste_xyz"], [43, 48, 161])
            self.assertEqual(placement["rotation_pivot_xyz"], [100, 50, 200])
            self.assertEqual(placement["footprint"]["rotated_width"], 114)
            self.assertEqual(placement["footprint"]["bounds_xz"], [43, 161, 157, 239])
            sites["sites"][0]["footprint"] = {"width": 78, "depth": 113}
            sites_path.write_text(json.dumps(sites), encoding="utf-8")
            mismatch = make_plan(sites_path, manifest_path)
            self.assertEqual(mismatch["placements"], [])
            self.assertTrue(mismatch["warnings"])

    def test_invalid_rotation_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            footprint_bounds(0, 0, 78, 114, 45)
        with self.assertRaises(ValueError):
            site_bounds({"x": 0, "z": 0, "footprint": {"width": 2, "depth": 2}, "rotation": 90.5})


if __name__ == "__main__":
    unittest.main()
