"""Plan local terrain adaptation without writing a Minecraft world.

The candidate workflow needs a terrain adaptation step, but this project still
has no tested Anvil writer.  This module therefore edits only an in-memory copy
of an analysis grid.  It can produce an offline audit grid and an operation
report; it cannot apply blocks to a world or prove foundation/vanilla-structure
safety.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Iterable

import numpy as np

if __package__ in {None, ""}:  # Allow direct script execution.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analysis.analyze_world import save_grid
from core.config import KingdomConfig
from core.footprint import Bounds, expand_bounds, site_bounds
from core.terrain_adapt import TerrainGrid
from tools.collision_check import check_sites


Rect = tuple[int, int, int, int]


def _overlaps_or_touches(first: Rect, second: Rect) -> bool:
    """Return whether two half-open rectangles need a shared edit component."""
    return (
        first[0] <= second[2] and second[0] <= first[2]
        and first[1] <= second[3] and second[1] <= first[3]
    )


def _components(rectangles: list[Rect]) -> list[list[int]]:
    """Group rectangles whose adaptation zones interact."""
    parent = list(range(len(rectangles)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for first in range(len(rectangles)):
        for second in range(first):
            if _overlaps_or_touches(rectangles[first], rectangles[second]):
                a, b = find(first), find(second)
                if a != b:
                    parent[b] = a
    groups: dict[int, list[int]] = {}
    for index in range(len(rectangles)):
        groups.setdefault(find(index), []).append(index)
    return list(groups.values())


def _protected_mask(grid: TerrainGrid, config: KingdomConfig, border_width: int) -> np.ndarray:
    """Protect all margin/outside cells and the kingdom's inner border zone.

    Candidate sites are inside the editable kingdom interior.  Conservatively
    protecting the margin as well prevents an offline plan from accidentally
    changing terrain needed for outside-chunk continuity.
    """
    if border_width < 0:
        raise ValueError("border width cannot be negative")
    xs = grid.origin_x + np.arange(grid.shape[0], dtype=np.int64)[:, None] * grid.sample_step
    zs = grid.origin_z + np.arange(grid.shape[1], dtype=np.int64)[None, :] * grid.sample_step
    inside = (
        (xs >= config.min_x) & (xs < config.max_x)
        & (zs >= config.min_z) & (zs < config.max_z)
    )
    border = (
        (xs >= config.min_x) & (xs < config.min_x + border_width)
        | (xs >= config.max_x - border_width) & (xs < config.max_x)
        | (zs >= config.min_z) & (zs < config.min_z + border_width)
        | (zs >= config.max_z - border_width) & (zs < config.max_z)
    )
    return ~(inside & ~border)


def _site_target(grid: TerrainGrid, bounds: Rect) -> int:
    """Choose an integer foundation height from dry cells in a footprint."""
    x0, z0, x1, z1 = bounds
    ox, oz = grid.origin_x, grid.origin_z
    if x0 < ox or z0 < oz or x1 > ox + grid.shape[0] or z1 > oz + grid.shape[1]:
        raise ValueError(f"footprint {bounds} extends outside the analysis grid")
    heights = grid.heights[x0 - ox:x1 - ox, z0 - oz:z1 - oz]
    water = grid.water[x0 - ox:x1 - ox, z0 - oz:z1 - oz]
    seen = grid.seen[x0 - ox:x1 - ox, z0 - oz:z1 - oz]
    dry = heights[seen & ~water & np.isfinite(heights)]
    if not len(dry):
        raise ValueError(f"footprint {bounds} has no seen dry terrain samples")
    target = math.ceil(float(np.median(dry)))
    if np.any(water & seen):
        # A filled site must be above the highest water surface in its exact
        # footprint, not merely above the median dry ground.
        target = max(target, math.ceil(float(np.max(heights[water & seen])) + 1))
    return int(target)


def _distance_field(
    grid: TerrainGrid,
    inner: list[Rect],
    outer: list[Rect],
    bbox: Rect,
) -> tuple[tuple[int, int, int, int], np.ndarray, np.ndarray, np.ndarray] | None:
    """Return cropped distance-to-inner and rectangle membership masks."""
    ox, oz = grid.origin_x, grid.origin_z
    x0 = max(0, bbox[0] - ox)
    x1 = min(grid.shape[0], bbox[2] - ox)
    z0 = max(0, bbox[1] - oz)
    z1 = min(grid.shape[1], bbox[3] - oz)
    if x0 >= x1 or z0 >= z1:
        return None
    xs = np.arange(x0, x1, dtype=np.float64)[:, None] + ox
    zs = np.arange(z0, z1, dtype=np.float64)[None, :] + oz
    distance = np.full((x1 - x0, z1 - z0), np.inf, dtype=np.float64)
    inside = np.zeros(distance.shape, dtype=bool)
    outer_mask = np.zeros(distance.shape, dtype=bool)
    for rx0, rz0, rx1, rz1 in inner:
        dx = np.maximum(np.maximum(rx0 - xs, xs - (rx1 - 1)), 0)
        dz = np.maximum(np.maximum(rz0 - zs, zs - (rz1 - 1)), 0)
        distance = np.minimum(distance, np.hypot(dx, dz))
        inside |= (dx == 0) & (dz == 0)
    for rx0, rz0, rx1, rz1 in outer:
        outer_mask |= (xs >= rx0) & (xs < rx1) & (zs >= rz0) & (zs < rz1)
    return (x0, x1, z0, z1), distance, inside, outer_mask


def _array_changed(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    changed = before != after
    if before.dtype.kind in {"f", "c"} or after.dtype.kind in {"f", "c"}:
        changed &= ~(np.isnan(before) & np.isnan(after))
    return changed


def _arrays_equal(before: np.ndarray, after: np.ndarray) -> bool:
    """Compare arrays while treating matching NaN terrain samples as equal."""
    if before.dtype.kind in {"f", "c"} or after.dtype.kind in {"f", "c"}:
        return bool(np.array_equal(before, after, equal_nan=True))
    return bool(np.array_equal(before, after))


def adapt_terrain(
    grid: TerrainGrid,
    sites: Iterable[dict[str, object]],
    config: KingdomConfig,
    *,
    flat_margin: int = 1,
    blend_width: int = 2,
    border_width: int = 16,
) -> tuple[TerrainGrid, dict[str, object]]:
    """Return an edited grid copy and a serializable adaptation report.

    Exact footprints are flattened with a small local margin.  Nearby zones
    are grouped so their blend operations cannot overwrite one another.  Water
    in the flattened inner zone is cleared only when the selected integer
    target is above its original surface.  All edits are skipped in protected
    cells and unseen cells.
    """
    if grid.sample_step != 1:
        raise ValueError("terrain adaptation planning requires a step-1 grid")
    if flat_margin < 0 or blend_width < 1:
        raise ValueError("flat_margin must be non-negative and blend_width must be positive")
    site_list = list(sites)
    if not site_list:
        raise ValueError("at least one site is required")
    original = grid.copy()
    work = grid.copy()
    protected = _protected_mask(grid, config, border_width)
    bounds = [site_bounds(site) for site in site_list]
    base_targets = [_site_target(grid, bound) for bound in bounds]
    inner = [expand_bounds(bound, flat_margin) for bound in bounds]
    outer = [expand_bounds(bound, blend_width) for bound in inner]
    groups = _components(outer)
    component_targets: dict[int, int] = {}
    component_reports: list[dict[str, object]] = []

    for indices in groups:
        inner_rects = [inner[index] for index in indices]
        outer_rects = [outer[index] for index in indices]
        bbox = (
            min(rect[0] for rect in outer_rects), min(rect[1] for rect in outer_rects),
            max(rect[2] for rect in outer_rects), max(rect[3] for rect in outer_rects),
        )
        field = _distance_field(grid, inner_rects, outer_rects, bbox)
        if field is None:
            continue
        (x0, x1, z0, z1), distance, inside, outer_mask = field
        target = max(base_targets[index] for index in indices)
        # Include water in the whole inner adaptation zone.  This avoids
        # leaving a water surface below a cleared inner cell at the margin.
        old_water = original.water[x0:x1, z0:z1]
        old_heights = original.heights[x0:x1, z0:z1]
        inner_water = old_water & inside & original.seen[x0:x1, z0:z1]
        if np.any(inner_water):
            target = max(target, math.ceil(float(np.max(old_heights[inner_water])) + 1))
        for index in indices:
            component_targets[index] = target

        old_h = work.heights[x0:x1, z0:z1].copy()
        old_water = work.water[x0:x1, z0:z1].copy()
        old_trees = work.trees[x0:x1, z0:z1].copy()
        editable = (
            outer_mask & ~protected[x0:x1, z0:z1]
            & work.seen[x0:x1, z0:z1] & np.isfinite(old_h) & (distance < blend_width)
        )
        q = np.clip(distance / blend_width, 0.0, 1.0)
        factor = 1.0 - q * q * (3.0 - 2.0 * q)
        factor[inside] = 1.0
        new_h = old_h + (target - old_h) * factor
        # In the outer blend ring, retain an existing water surface rather
        # than lowering its height while leaving the water mask unchanged.
        new_h = np.where(old_water & ~inside, np.maximum(new_h, old_h), new_h)
        new_h = np.where(editable, new_h, old_h)
        clear = editable & inside
        new_water = old_water.copy()
        new_water[clear] = False
        new_trees = old_trees.copy()
        new_trees[clear] = 0
        work.heights[x0:x1, z0:z1] = new_h
        work.water[x0:x1, z0:z1] = new_water
        work.trees[x0:x1, z0:z1] = new_trees
        component_reports.append({
            "site_ids": [str(site_list[index].get("id", index)) for index in indices],
            "target_y": int(target),
            "inner_bounds": [list(rect) for rect in inner_rects],
            "outer_bounds": [list(rect) for rect in outer_rects],
            "changed_cells": int(np.count_nonzero(
                (new_h != old_h) | (new_water != old_water) | (new_trees != old_trees)
            )),
            "water_cleared_cells": int(np.count_nonzero(old_water & ~new_water)),
            "protected_cells_skipped": int(np.count_nonzero(outer_mask & protected[x0:x1, z0:z1])),
        })

    # Verify both input immutability and the protected mask before returning.
    for name in ("heights", "water", "biomes", "trees", "seen"):
        if not _arrays_equal(getattr(grid, name), getattr(original, name)):
            raise AssertionError(f"input grid was mutated in {name}")
        before = getattr(original, name)
        after = getattr(work, name)
        if not _arrays_equal(before[protected], after[protected]):
            raise AssertionError(f"protected terrain changed in {name}")

    height_changed = _array_changed(original.heights, work.heights)
    water_changed = _array_changed(original.water, work.water)
    trees_changed = _array_changed(original.trees, work.trees)
    changed = height_changed | water_changed | trees_changed
    site_reports: list[dict[str, object]] = []
    unresolved: list[str] = []
    for index, (site, bound) in enumerate(zip(site_list, bounds)):
        x0, z0, x1, z1 = bound
        ox, oz = grid.origin_x, grid.origin_z
        xs = slice(x0 - ox, x1 - ox)
        zs = slice(z0 - oz, z1 - oz)
        after_h = work.heights[xs, zs]
        after_w = work.water[xs, zs]
        editable = ~protected[xs, zs] & work.seen[xs, zs]
        target = component_targets.get(index, base_targets[index])
        fully_adapted = bool(
            np.all(work.seen[xs, zs]) and np.all(np.isfinite(after_h))
            and np.all(after_h[editable] == target) and not np.any(after_w[editable])
        )
        if not fully_adapted:
            unresolved.append(str(site.get("id", index)))
        site_reports.append({
            "id": str(site.get("id", index)),
            "kind": str(site.get("kind", "unknown")),
            "bounds": list(bound),
            "base_target_y": int(base_targets[index]),
            "target_y": int(target),
            "water_samples_before": int(np.count_nonzero(original.water[xs, zs])),
            "water_samples_after": int(np.count_nonzero(after_w)),
            "fully_adapted_offline": fully_adapted,
        })

    pending = [
        "offline grid adaptation only; no Minecraft world was modified",
        "apply and verify the plan on a working world copy",
        "foundation, floating-block, vanilla-structure, border, and in-game verification remain pending",
    ]
    if unresolved:
        pending.append("unresolved sites require manual review: " + ", ".join(unresolved))
    report: dict[str, object] = {
        "status": "offline_adaptation_plan_not_applied",
        "site_count": len(site_list),
        "parameters": {
            "flat_margin": int(flat_margin),
            "blend_width": int(blend_width),
            "border_width": int(border_width),
            "sample_step": int(grid.sample_step),
        },
        "changed_cells": int(np.count_nonzero(changed)),
        "height_changed_cells": int(np.count_nonzero(height_changed)),
        "water_cleared_cells": int(np.count_nonzero(original.water & ~work.water)),
        "trees_cleared_cells": int(np.count_nonzero((original.trees > 0) & (work.trees == 0))),
        "protected_cells": int(np.count_nonzero(protected)),
        "original_grid_unchanged": True,
        "protected_terrain_unchanged": True,
        "components": component_reports,
        "sites": site_reports,
        "unresolved_sites": unresolved,
        "paste_allowed": False,
        "verification_complete": False,
        "pending": pending,
    }
    return work, report


def _load_grid(path: Path) -> TerrainGrid:
    with np.load(path, allow_pickle=True) as data:
        return TerrainGrid(
            data["heights"], data["water"], data["biomes"], data["trees"],
            int(data["origin_x"]), int(data["origin_z"]), int(data["sample_step"]), data["seen"],
        )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sites", required=True, help="candidate sites JSON")
    parser.add_argument("--terrain", required=True, help="full-resolution terrain NPZ")
    parser.add_argument("--output-dir", required=True, help="separate adaptation output directory")
    parser.add_argument("--flat-margin", type=int, default=1)
    parser.add_argument("--blend-width", type=int, default=2)
    parser.add_argument("--border-width", type=int, default=16)
    args = parser.parse_args()

    sites_path = Path(args.sites)
    terrain_path = Path(args.terrain)
    output = Path(args.output_dir)
    sites_data = json.loads(sites_path.read_text(encoding="utf-8"))
    sites = list(sites_data.get("sites", []))
    config = KingdomConfig(**sites_data["config"])
    grid = _load_grid(terrain_path)
    adapted, plan = adapt_terrain(
        grid, sites, config, flat_margin=args.flat_margin,
        blend_width=args.blend_width, border_width=args.border_width,
    )
    output.mkdir(parents=True, exist_ok=True)
    plan["source"] = {
        "sites": str(sites_path), "sites_sha256": _sha256(sites_path),
        "terrain": str(terrain_path), "terrain_sha256": _sha256(terrain_path),
        "world_modified": False,
    }
    adapted_metrics = {
        "source_terrain": str(terrain_path),
        "adaptation": "offline_plan_only",
        "flat_margin": args.flat_margin,
        "blend_width": args.blend_width,
    }
    save_grid(adapted, output / "terrain-adapted.npz", adapted_metrics)
    plan["source"]["adapted_terrain_sha256"] = _sha256(output / "terrain-adapted.npz")
    (output / "adaptation-plan.json").write_text(
        json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    terrain_arrays = {
        "heights": adapted.heights, "water": adapted.water, "seen": adapted.seen,
        "origin_x": adapted.origin_x, "origin_z": adapted.origin_z,
        "sample_step": adapted.sample_step,
    }
    audit_sites = dict(sites_data)
    audit_sites["status"] = "adaptation_planned_not_applied"
    collision = check_sites(audit_sites, sites, terrain_arrays)
    (output / "collision-adapted.json").write_text(
        json.dumps(collision, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "output_dir": str(output), "changed_cells": plan["changed_cells"],
        "water_cleared_cells": plan["water_cleared_cells"],
        "unresolved_sites": plan["unresolved_sites"],
        "collision_checks_passed": collision["checks_passed"],
        "collision_errors": collision["errors"],
        "sampled_water_sites": collision["sampled_water_sites"],
        "passed": collision["passed"], "verification_complete": collision["verification_complete"],
        "world_modified": False,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
