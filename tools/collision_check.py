"""Collision, terrain-suitability, foundation, and basic lighting checks."""
from __future__ import annotations

import argparse
import json
import math
from collections import deque
from pathlib import Path

import numpy as np

if __package__ in {None, ""}:  # Allow direct script execution.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.footprint import Bounds, bounds_overlap, has_exact_footprint, site_bounds
from core.schematic import load_schematic


LIGHT_BLOCKS = {
    "minecraft:lantern", "minecraft:soul_lantern", "minecraft:redstone_lamp",
    "minecraft:torch", "minecraft:soul_torch", "minecraft:beacon", "minecraft:sea_lantern",
    "minecraft:glow_lichen", "minecraft:magma_block", "minecraft:fire",
}


def _load_sites(path: Path) -> tuple[dict[str, object], list[dict[str, object]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data, list(data.get("sites", []))


def _terrain_arrays(path: Path | None) -> dict[str, np.ndarray] | None:
    if path is None:
        return None
    with np.load(path, allow_pickle=True) as data:
        return {key: data[key] for key in data.files}


def check_sites(sites_data: dict[str, object], sites: list[dict[str, object]], terrain: dict[str, np.ndarray] | None = None) -> dict[str, object]:
    """Check site bounding boxes and, when available, water/slope suitability."""
    errors: list[str] = []
    warnings: list[str] = []
    overlaps: list[dict[str, object]] = []
    bounds: list[Bounds | None] = []
    fallback_ids: list[str] = []
    for site in sites:
        try:
            bounds.append(site_bounds(site))
            if not has_exact_footprint(site):
                fallback_ids.append(str(site.get("id", "unknown")))
        except (KeyError, TypeError, ValueError) as exc:
            bounds.append(None)
            errors.append(f"{site.get('id', 'unknown')}: invalid footprint/bounds: {exc}")
    if fallback_ids:
        warnings.append(
            f"{len(fallback_ids)} sites lack exact footprint metadata; conservative radius bounds were used: "
            + ", ".join(fallback_ids)
        )
    for index, first in enumerate(sites):
        for second_index in range(index + 1, len(sites)):
            second = sites[second_index]
            first_bounds, second_bounds = bounds[index], bounds[second_index]
            if first_bounds is None or second_bounds is None:
                continue
            if bounds_overlap(first_bounds, second_bounds):
                dx = abs(int(first["x"]) - int(second["x"]))
                dz = abs(int(first["z"]) - int(second["z"]))
                overlaps.append({
                    "a": first.get("id"), "b": second.get("id"), "dx": dx, "dz": dz,
                    "bounds_a": list(first_bounds), "bounds_b": list(second_bounds),
                })
    if overlaps:
        errors.append(f"{len(overlaps)} site footprint overlaps require review")
    terrain_sample_step: int | None = None
    sampled_water_sites: list[str] = []
    if terrain is not None:
        heights = terrain["heights"]
        water = terrain["water"]
        seen = terrain["seen"]
        origin_x = int(terrain["origin_x"])
        origin_z = int(terrain["origin_z"])
        step = int(terrain["sample_step"])
        terrain_sample_step = step
        if step <= 0:
            raise ValueError("terrain sample_step must be positive")
        shape_x, shape_z = heights.shape
        grid_max_x = origin_x + shape_x * step
        grid_max_z = origin_z + shape_z * step
        # Central differences are calculated once; samples without valid
        # neighbours remain NaN and are covered by the full-resolution pending
        # check rather than being treated as flat ground.
        slopes = np.full(heights.shape, np.nan, dtype=np.float64)
        if shape_x >= 3 and shape_z >= 3:
            dx = (heights[2:, 1:-1] - heights[:-2, 1:-1]) / (2 * step)
            dz = (heights[1:-1, 2:] - heights[1:-1, :-2]) / (2 * step)
            slopes[1:-1, 1:-1] = np.hypot(dx, dz)

        def sample_range(origin: int, size: int, lower: int, upper: int) -> tuple[int, int]:
            start = max(0, math.ceil((lower - origin) / step))
            stop = min(size, math.ceil((upper - origin) / step))
            return start, max(start, stop)

        for site, exact_bounds in zip(sites, bounds):
            if exact_bounds is None:
                continue
            site_id = site.get("id", "unknown")
            center_x = (int(site["x"]) - origin_x) // step
            center_z = (int(site["z"]) - origin_z) // step
            if (
                0 <= center_x < shape_x and 0 <= center_z < shape_z
                and seen[center_x, center_z] and water[center_x, center_z]
            ):
                errors.append(f"{site_id}: site center is in surface water")
            min_x, min_z, max_x, max_z = exact_bounds
            if min_x < origin_x or min_z < origin_z or max_x > grid_max_x or max_z > grid_max_z:
                errors.append(f"{site_id}: footprint extends outside sampled terrain grid")
                continue
            x_start, x_stop = sample_range(origin_x, shape_x, min_x, max_x)
            z_start, z_stop = sample_range(origin_z, shape_z, min_z, max_z)
            if x_start >= x_stop or z_start >= z_stop:
                errors.append(f"{site_id}: footprint contains no terrain samples")
                continue
            xs = slice(x_start, x_stop)
            zs = slice(z_start, z_stop)
            sample_heights = heights[xs, zs]
            sample_seen = seen[xs, zs]
            if not np.all(sample_seen & np.isfinite(sample_heights)):
                errors.append(f"{site_id}: footprint contains unseen or non-finite terrain samples")
                continue
            if np.any(water[xs, zs]):
                sampled_water_sites.append(str(site_id))
                warnings.append(f"{site_id}: footprint contains surface water samples; inspect shoreline/depth and adapt terrain")
            sample_slopes = slopes[xs, zs]
            finite_slopes = sample_slopes[np.isfinite(sample_slopes)]
            if len(finite_slopes) and float(np.max(finite_slopes)) > 2.8 and site.get("kind") not in {"castle", "ruins", "watchtower"}:
                errors.append(f"{site_id}: footprint slope {float(np.max(finite_slopes)):.2f} is too steep")
    pending: list[str] = []
    if terrain is not None and sites:
        if terrain_sample_step == 1:
            message = (
                "foundation and in-game terrain verification remain pending; "
                "full-resolution footprint water/slope checks are not in-game verification"
            )
        else:
            message = (
                "full-resolution per-block water/slope/foundation verification requires "
                "world data; sampled footprint checks are not in-game verification"
            )
        warnings.append(message)
        pending.append(message)
    if terrain is None:
        message = "terrain water/slope checks pending: supply --terrain"
        warnings.append(message)
        pending.append(message)
    message = "vanilla structure collision check pending: supply base-world structure data"
    warnings.append(message)
    pending.append(message)
    return {
        "status": str(sites_data.get("status", "unknown")),
        "passed": not errors and not pending,
        "checks_passed": not errors,
        "verification_complete": not pending,
        "pending": pending,
        "errors": errors,
        "warnings": warnings,
        "overlaps": overlaps,
        "site_count": len(sites),
        "footprint_method": "conservative_radius_fallback" if fallback_ids else "exact_rotated_rectangles",
        "footprint_fallback_sites": fallback_ids,
        "terrain_check_scope": (
            "full_resolution_footprints" if terrain_sample_step == 1
            else "sampled_footprints" if terrain is not None else "pending"
        ),
        "terrain_sample_step": terrain_sample_step,
        "sampled_water_sites": sampled_water_sites,
    }


def check_module(path: str | Path) -> dict[str, object]:
    """Check basic foundation support and enclosed-air lighting warnings."""
    volume = load_schematic(path)
    data = volume.data
    width, height, depth = volume.size
    unsupported_columns = 0
    for x in range(width):
        for z in range(depth):
            occupied = np.flatnonzero(data[x, :, z])
            if not len(occupied) or int(occupied[-1]) < 3:
                continue
            if not np.any(data[x, 0:2, z] != 0):
                unsupported_columns += 1
    # Flood-fill air from the volume boundary.  Remaining air components are
    # candidates for enclosed, potentially dark rooms; this is a warning check,
    # not a substitute for in-game light verification.
    air = data == 0
    outside = np.zeros_like(air, dtype=bool)
    queue: deque[tuple[int, int, int]] = deque()
    for x in range(width):
        for z in range(depth):
            for y in (0, height - 1):
                if air[x, y, z] and not outside[x, y, z]:
                    outside[x, y, z] = True
                    queue.append((x, y, z))
    for y in range(height):
        for z in range(depth):
            for x in (0, width - 1):
                if air[x, y, z] and not outside[x, y, z]:
                    outside[x, y, z] = True
                    queue.append((x, y, z))
        for x in range(width):
            for z in (0, depth - 1):
                if air[x, y, z] and not outside[x, y, z]:
                    outside[x, y, z] = True
                    queue.append((x, y, z))
    while queue:
        x, y, z = queue.popleft()
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            nx, ny, nz = x + dx, y + dy, z + dz
            if 0 <= nx < width and 0 <= ny < height and 0 <= nz < depth and air[nx, ny, nz] and not outside[nx, ny, nz]:
                outside[nx, ny, nz] = True
                queue.append((nx, ny, nz))
    enclosed = air & ~outside
    dark_components = 0
    if np.any(enclosed):
        # Label enclosed components with a simple flood fill and inspect their
        # neighboring blocks for a light source.
        visited = np.zeros_like(enclosed, dtype=bool)
        for start in np.argwhere(enclosed):
            sx, sy, sz = (int(v) for v in start)
            if visited[sx, sy, sz]:
                continue
            component: list[tuple[int, int, int]] = []
            queue = deque([(sx, sy, sz)])
            visited[sx, sy, sz] = True
            has_light = False
            while queue:
                x, y, z = queue.popleft()
                component.append((x, y, z))
                for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    nx, ny, nz = x + dx, y + dy, z + dz
                    if not (0 <= nx < width and 0 <= ny < height and 0 <= nz < depth):
                        continue
                    neighbor = volume.palette[int(data[nx, ny, nz])]
                    if neighbor in LIGHT_BLOCKS:
                        has_light = True
                    if enclosed[nx, ny, nz] and not visited[nx, ny, nz]:
                        visited[nx, ny, nz] = True
                        queue.append((nx, ny, nz))
            if not has_light:
                dark_components += 1
    warnings: list[str] = []
    if unsupported_columns:
        warnings.append(f"{unsupported_columns} columns have elevated blocks but no local foundation; inspect intentional overhangs")
    if dark_components:
        warnings.append(f"{dark_components} enclosed air components have no adjacent light block; verify in game")
    pending = warnings + ["in-game foundation and lighting review required"]
    return {
        "file": str(path),
        "passed": True,
        "verification_complete": False,
        "pending": pending,
        "warnings": warnings,
        "unsupported_columns": unsupported_columns,
        "enclosed_air_components_without_light": dark_components,
        "manual_in_game_light_check_required": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sites", help="sites.json or explicitly labelled demo sites")
    parser.add_argument("--terrain", help="terrain.npz produced by analysis")
    parser.add_argument("--schem-dir", help="optional directory of module schematics")
    parser.add_argument("--output", help="write JSON report")
    parser.add_argument("--allow-pending", action="store_true")
    args = parser.parse_args()
    report: dict[str, object] = {}
    failed = False
    pending = False
    if args.sites:
        sites_data, sites = _load_sites(Path(args.sites))
        terrain = _terrain_arrays(Path(args.terrain)) if args.terrain else None
        result = check_sites(sites_data, sites, terrain)
        report["sites"] = result
        failed = failed or not result["checks_passed"]
        pending = pending or not bool(sites) or bool(result.get("pending"))
    else:
        report["sites"] = {"passed": False, "status": "pending", "errors": ["no sites.json supplied"]}
        failed = True
        pending = True
    if args.schem_dir:
        paths = sorted(Path(args.schem_dir).glob("*.schem"))
        modules = [check_module(path) for path in paths]
        module_passed = bool(paths) and all(result["passed"] for result in modules)
        report["modules"] = {
            "passed": module_passed,
            "files_checked": len(modules),
            "results": modules,
            "pending": any(result.get("pending") for result in modules) or not paths,
        }
        failed = failed or not module_passed
        pending = pending or bool(report["modules"]["pending"])
    report["checks_passed"] = not failed
    report["passed"] = not failed and not pending
    report["pending"] = pending
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    if failed and not args.allow_pending:
        raise SystemExit(1)
    if pending and not args.allow_pending:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
