"""Deterministic, terrain-scored site selection for Kingdom Aeria.

The selector never invents terrain.  If a grid contains unseen cells, those
cells are excluded.  Demo grids are explicitly marked and must not be mistaken
for a selected world region.
"""
from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np

from core.config import KingdomConfig
from core.footprint import (
    bounds_overlap, expand_bounds, footprint_bounds, footprint_radius, site_bounds,
)
from core.module_catalog import SITE_MODULE_IDS, module_for_site, site_footprint as module_site_footprint
from core.noise import random_for
from core.terrain_adapt import TerrainGrid


@dataclass
class Site:
    id: str
    kind: str
    name: str
    x: int
    z: int
    y: int
    radius: int
    biome: str
    score: float
    rotation: int = 0
    module: str | None = None
    footprint: tuple[int, int] | None = None
    metadata: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        result: dict[str, object] = {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "radius": self.radius,
            "biome": self.biome,
            "score": round(self.score, 4),
            "rotation": self.rotation,
            "metadata": self.metadata,
        }
        if self.module is not None:
            result["module"] = self.module
        if self.footprint is not None:
            result["footprint"] = {"width": self.footprint[0], "depth": self.footprint[1]}
        return result


@dataclass
class SiteSelectionResult:
    sites: list[Site]
    warnings: list[str]
    status: str
    metrics: dict[str, float]

    def to_dict(self, config: KingdomConfig) -> dict[str, object]:
        return {
            "status": self.status,
            "kingdom": "Aeria",
            "config": config.to_dict(),
            "coordinate_convention": "Minecraft Java: +X east, +Z south, +Y up",
            "sites": [site.to_dict() for site in self.sites],
            "warnings": self.warnings,
            "metrics": self.metrics,
        }


# Original names; no layout or names are copied from an existing kingdom map.
VILLAGE_NAMES = (
    "Alderbrook", "Nereid's Reach", "Vinefall", "Deepdelve", "Highpasture",
    "Mosswick", "Reedwater", "Stonefold", "Emberfield", "Willowmere",
    "Frosthollow", "Sunmeadow", "Tanglewood", "Bramblewatch",
)
WINDMILL_NAMES = ("Galecrest", "Westwind Rise", "Cloudmill", "Breeze Spur", "Skyvane", "Northloft")
TOWER_NAMES = ("Watch", "Beacon", "Lookout", "Sentri", "Aegis", "Farmark")
RUIN_NAMES = ("Old Aerie", "Sunken Archive", "Broken Crown", "Moss tomb", "Starfall Ruin")

# Approximate half-extents used only for terrain-feature sampling.  They are
# intentionally not collision footprints; exact rectangle metadata is stored
# on each selected site.
SITE_SEARCH_RADIUS_BLOCKS = {
    "capital": 80, "castle": 50, "small_town": 52, "cathedral": 58,
    "village": 52, "windmill": 23, "watchtower": 8, "fort": 28,
    "ruins": 25, "landmark": 18,
}


def site_radius(kind: str) -> int:
    """Return a conservative collision/fallback radius covering every variant.

    This is deliberately a circumscribed radius: a rectangle's corners are
    farther from its center than either half-dimension.  Exact collision still
    uses the rectangle in ``Site.footprint``; this radius is for terrain search
    and backwards-compatible fallback records.
    """
    modules = SITE_MODULE_IDS.get(kind)
    if not modules:
        return 18
    return max(
        3,
        max(footprint_radius(*module_site_footprint(kind, index)) for index in range(len(modules))),
    )


def _distance_field(grid: TerrainGrid, sources: np.ndarray) -> np.ndarray:
    """Multi-source Manhattan distance in world blocks, computed once per grid."""
    distances = np.full(grid.shape, 1_000_000.0, dtype=np.float32)
    queue: deque[tuple[int, int]] = deque()
    for x, z in np.argwhere(sources):
        distances[x, z] = 0.0
        queue.append((int(x), int(z)))
    while queue:
        x, z = queue.popleft()
        next_distance = float(distances[x, z]) + grid.sample_step
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = x + dx, z + dz
            if 0 <= nx < grid.shape[0] and 0 <= nz < grid.shape[1] and next_distance < distances[nx, nz]:
                distances[nx, nz] = next_distance
                queue.append((nx, nz))
    return distances


def _slope_field(grid: TerrainGrid) -> np.ndarray:
    heights = grid.heights.copy()
    if not np.all(np.isfinite(heights)):
        finite = heights[np.isfinite(heights)]
        heights[~np.isfinite(heights)] = float(np.median(finite)) if len(finite) else 0.0
    dy, dx = np.gradient(heights, grid.sample_step, grid.sample_step)
    return np.hypot(dx, dy).astype(np.float32)


def _mode_biome(values: np.ndarray) -> str:
    flat = [str(value) for value in values.flat if str(value)]
    if not flat:
        return "unknown"
    unique, counts = np.unique(np.asarray(flat), return_counts=True)
    return str(unique[int(np.argmax(counts))])


class SiteSelector:
    """Select sites by local terrain features, spacing, and edge falloff."""

    def __init__(
        self, grid: TerrainGrid, config: KingdomConfig, status: str = "selected_from_analysis",
        audit_grid: TerrainGrid | None = None,
    ) -> None:
        self.grid = grid
        # Scoring and roads use the supplied grid.  A finer audit grid can be
        # supplied when footprint safety must be checked at full resolution.
        self.audit_grid = audit_grid if audit_grid is not None else grid
        self.config = config
        self.status = status
        # Demo and real layouts use the same physical module footprints.  A
        # smaller synthetic kingdom may fit fewer sites; it must never shrink
        # a schematic's collision radius to make the demo appear successful.
        self.slope = _slope_field(grid)
        self.audit_slope = self.slope if self.audit_grid is grid else _slope_field(self.audit_grid)
        self.water_distance = _distance_field(grid, grid.water & grid.seen)
        finite_heights = grid.heights[grid.seen & np.isfinite(grid.heights)]
        self.height_min = float(np.min(finite_heights)) if len(finite_heights) else 0.0
        self.height_max = float(np.max(finite_heights)) if len(finite_heights) else 100.0
        self.warnings: list[str] = []
        self.rng = random_for(config.seed, "site-selection")

    def _patch(self, gx: int, gz: int, radius_blocks: int) -> tuple[slice, slice]:
        radius = max(1, int(math.ceil(radius_blocks / self.grid.sample_step)))
        return (
            slice(max(0, gx - radius), min(self.grid.shape[0], gx + radius + 1)),
            slice(max(0, gz - radius), min(self.grid.shape[1], gz + radius + 1)),
        )

    def _features(self, gx: int, gz: int, radius: int) -> dict[str, float | str]:
        xs, zs = self._patch(gx, gz, radius)
        seen = self.grid.seen[xs, zs]
        heights = self.grid.heights[xs, zs]
        slopes = self.slope[xs, zs]
        trees = self.grid.trees[xs, zs]
        valid_heights = heights[seen & np.isfinite(heights)]
        valid_slopes = slopes[seen & np.isfinite(slopes)]
        valid_trees = trees[seen & np.isfinite(trees)]
        height = float(self.grid.heights[gx, gz])
        mean_slope = float(np.mean(valid_slopes)) if len(valid_slopes) else 99.0
        tree_density = float(np.mean(valid_trees)) if len(valid_trees) else 0.0
        flatness = 1.0 / (1.0 + mean_slope)
        water_distance = float(self.water_distance[gx, gz])
        biome = _mode_biome(self.grid.biomes[xs, zs])
        return {
            "height": height,
            "mean_slope": mean_slope,
            "flatness": flatness,
            "tree_density": tree_density,
            "water_distance": water_distance,
            "biome": biome,
        }

    def _edge_factor(self, gx: int, gz: int) -> float:
        x, z = self.grid.grid_to_world(gx, gz)
        distances = [
            x - self.config.min_x,
            self.config.max_x - 1 - x,
            z - self.config.min_z,
            self.config.max_z - 1 - z,
        ]
        edge_distance = max(0, min(distances))
        # Density gradually decreases over the outer quarter of the kingdom.
        falloff_distance = max(1, self.config.kingdom_size // 4)
        t = min(1.0, edge_distance / falloff_distance)
        return 0.35 + 0.65 * t

    def _allowed_cell(self, gx: int, gz: int, border: int = 32) -> bool:
        if not self.grid.seen[gx, gz] or not np.isfinite(self.grid.heights[gx, gz]):
            return False
        x, z = self.grid.grid_to_world(gx, gz)
        if not self.config.contains_kingdom(x, z):
            return False
        if self.config.in_border_zone(x, z, border):
            return False
        return not bool(self.grid.water[gx, gz])

    def _footprint_allowed(
        self, x: int, z: int, width: int, depth: int, rotation: int, border: int = 32,
        kind: str | None = None,
    ) -> bool:
        """Check exact geometry and all terrain samples inside a candidate footprint."""
        min_x, min_z, max_x, max_z = footprint_bounds(x, z, width, depth, rotation)
        # Bounds are half-open: max_x/max_z are exclusive, so the last occupied
        # block is one less.  Keep every occupied block outside the transition
        # zone, rather than checking only the site reference block.
        if (
            min_x < self.config.min_x + border
            or min_z < self.config.min_z + border
            or max_x > self.config.max_x - border
            or max_z > self.config.max_z - border
        ):
            return False
        audit = self.audit_grid
        center = audit.world_to_grid(x, z)
        if center is not None and audit.seen[center] and audit.water[center]:
            return False

        def sample_range(origin: int, step: int, size: int, lower: int, upper: int) -> tuple[int, int]:
            # First sample >= lower and first sample >= upper (exclusive).
            start = max(0, math.ceil((lower - origin) / step))
            stop = min(size, math.ceil((upper - origin) / step))
            return start, max(start, stop)

        x_start, x_stop = sample_range(
            audit.origin_x, audit.sample_step, audit.shape[0], min_x, max_x,
        )
        z_start, z_stop = sample_range(
            audit.origin_z, audit.sample_step, audit.shape[1], min_z, max_z,
        )
        if x_start >= x_stop or z_start >= z_stop:
            return False
        xs = slice(x_start, x_stop)
        zs = slice(z_start, z_stop)
        if not np.all(audit.seen[xs, zs] & np.isfinite(audit.heights[xs, zs])):
            return False
        if kind is not None and kind not in {"castle", "ruins", "watchtower"}:
            sample_slopes = self.audit_slope[xs, zs]
            finite_slopes = sample_slopes[np.isfinite(sample_slopes)]
            if len(finite_slopes) and float(np.max(finite_slopes)) > 2.8:
                return False
        return True

    def _score(self, kind: str, gx: int, gz: int, radius: int, existing: list[Site]) -> float:
        if not self._allowed_cell(gx, gz):
            return -math.inf
        features = self._features(gx, gz, radius)
        height = float(features["height"])
        slope = float(features["mean_slope"])
        flatness = float(features["flatness"])
        trees = float(features["tree_density"])
        water_distance = float(features["water_distance"])
        if slope > 2.8 and kind not in {"castle", "ruins", "watchtower"}:
            return -math.inf
        elevation = (height - self.height_min) / max(1.0, self.height_max - self.height_min)
        water_score = math.exp(-water_distance / 180.0) if water_distance < 1_000_000 else 0.0
        score = 0.0
        if kind == "capital":
            score = 5.0 * flatness + 2.0 * water_score + 1.2 * (1.0 - abs(elevation - 0.48))
            if water_distance > 500:
                score -= 2.0
        elif kind == "castle":
            score = 2.8 * elevation + 1.8 * flatness + 0.8 * (1.0 - trees)
            if existing:
                capital = next((site for site in existing if site.kind == "capital"), existing[0])
                distance = math.hypot(self.grid.grid_to_world(gx, gz)[0] - capital.x, self.grid.grid_to_world(gx, gz)[1] - capital.z)
                score += 2.0 * math.exp(-abs(distance - 220.0) / 180.0)
        elif kind == "windmill":
            score = 3.0 * elevation + 1.5 * (1.0 - trees) + 1.0 * flatness
        elif kind == "village":
            score = 3.8 * flatness + 2.8 * water_score + 0.8 * (1.0 - trees)
            if water_distance > 450:
                score -= 2.0
        elif kind == "watchtower":
            score = 4.0 * elevation + 1.2 * (1.0 - trees) + 0.8 * flatness
        elif kind == "fort":
            score = 2.8 * elevation + 2.0 * flatness + 0.8 * (1.0 - trees)
        elif kind == "small_town":
            score = 4.2 * flatness + 1.8 * water_score + 0.8 * (1.0 - abs(elevation - 0.5))
        elif kind == "ruins":
            score = 2.5 * trees + 2.0 * elevation + 0.8 * (1.0 - flatness)
        elif kind == "cathedral":
            score = 4.5 * flatness + 1.0 * (1.0 - trees) + 0.8 * (1.0 - abs(elevation - 0.5))
            if existing:
                capital = next((site for site in existing if site.kind == "capital"), existing[0])
                distance = math.hypot(self.grid.grid_to_world(gx, gz)[0] - capital.x, self.grid.grid_to_world(gx, gz)[1] - capital.z)
                score += 2.0 * math.exp(-abs(distance - 180.0) / 140.0)
        elif kind == "landmark":
            score = 3.0 * elevation + 1.5 * (1.0 - trees) + 0.5 * flatness
        else:
            raise ValueError(f"unknown site kind: {kind}")
        score *= self._edge_factor(gx, gz)
        # A tiny deterministic tie-breaker avoids grid-aligned monotony without
        # turning site selection into blind random placement.
        score += float(self.rng.random()) * 0.015
        return score

    @staticmethod
    def _minimum_distance(kind: str, size: int) -> int:
        scale = max(0.35, size / 1024.0)
        base = {
            "capital": 180, "castle": 145, "windmill": 72, "village": 92,
            "watchtower": 58, "fort": 88, "small_town": 155, "ruins": 72,
            "cathedral": 150, "landmark": 105,
        }.get(kind, 60)
        return max(24, int(base * scale))

    def _select_one(self, kind: str, count: int, existing: list[Site], prefix: str, names: Iterable[str]) -> list[Site]:
        if count <= 0:
            return []
        size = self.config.kingdom_size
        # Keep terrain sampling stable and independent of collision geometry.
        # The exact rotated footprint is checked separately during spacing.
        search_radius = SITE_SEARCH_RADIUS_BLOCKS.get(kind, 18)
        # Candidate anchors use at most a 4-block scoring grid.  Footprint
        # checks still use every sample in audit_grid (which may be step 1).
        steps = [max(4, self.grid.sample_step)]
        chosen: list[Site] = []
        name_list = list(names)
        gap = 12
        # Do not weaken the footprint, border, or spacing rules to make a dense
        # layout appear to fit.
        for step in steps:
            stride = max(1, step // self.grid.sample_step)
            candidates: list[tuple[float, int, int]] = []
            for gx in range(0, self.grid.shape[0], stride):
                for gz in range(0, self.grid.shape[1], stride):
                    score = self._score(kind, gx, gz, search_radius, existing)
                    if math.isfinite(score):
                        candidates.append((score, gx, gz))
            candidates.sort(key=lambda item: (-item[0], item[1], item[2]))
            for score, gx, gz in candidates:
                if len(chosen) >= count:
                    break
                site_index = len(chosen)
                module = module_for_site(kind, site_index)
                width, depth = module_site_footprint(kind, site_index)
                radius = footprint_radius(width, depth)
                # Rotation is stable for a given site index and seed.  It is
                # chosen before spacing so the exact rectangle is checked.
                rotation = int(random_for(self.config.seed, "site-rotation", kind, site_index).integers(4)) * 90
                x, z = self.grid.grid_to_world(gx, gz)
                if not self._footprint_allowed(x, z, width, depth, rotation, kind=kind):
                    continue
                candidate_bounds = footprint_bounds(x, z, width, depth, rotation)
                too_close = False
                for other in existing + chosen:
                    if math.hypot(x - other.x, z - other.z) < self._minimum_distance(kind, size):
                        too_close = True
                        break
                    other_bounds = site_bounds(other.to_dict())
                    if bounds_overlap(expand_bounds(candidate_bounds, gap), other_bounds):
                        too_close = True
                        break
                if too_close:
                    continue
                y = int(round(float(self.grid.heights[gx, gz]))) + 1
                site = Site(
                    id=f"{prefix}-{site_index + 1:02d}", kind=kind,
                    name=name_list[site_index % len(name_list)] if name_list else f"{kind} {site_index + 1}",
                    x=x, z=z, y=y, radius=radius,
                    biome=str(self._features(gx, gz, search_radius)["biome"]),
                    score=score, rotation=rotation, module=module, footprint=(width, depth),
                    metadata={"selection": "terrain_score", "grid_x": gx, "grid_z": gz},
                )
                chosen.append(site)
            if len(chosen) >= count:
                break
        if len(chosen) < count:
            self.warnings.append(f"{kind}: selected {len(chosen)} of requested {count}; increase terrain coverage or reduce spacing")
        return chosen

    def select(self) -> SiteSelectionResult:
        """Select the complete kingdom layout in a deterministic order."""
        existing: list[Site] = []
        size_factor = self.config.kingdom_size / 1024.0
        specs = [
            ("capital", 1, "capital", ("Kota Mahkota Angin",)),
            ("castle", 1, "castle", ("Kastil Vaeloria",)),
            ("cathedral", 1 if size_factor >= 0.5 else 0, "cathedral", ("Katedral Aeria",)),
            ("small_town", max(1 if size_factor >= 0.75 else 0, int(round(2 * size_factor))), "small_town", ("Benteng Pasar", "Kota Tepi Angin")),
            ("village", max(3 if size_factor < 0.5 else int(round(10 * size_factor)), 3), "village", VILLAGE_NAMES),
            ("windmill", max(2 if size_factor < 0.5 else int(round(6 * size_factor)), 2), "windmill", WINDMILL_NAMES),
            ("watchtower", max(5 if size_factor < 0.5 else int(round(14 * size_factor)), 5), "watchtower", TOWER_NAMES),
            ("fort", max(2 if size_factor < 0.5 else int(round(4 * size_factor)), 2), "fort", ("Benteng", "Pos Penjaga")),
            ("ruins", max(2 if size_factor < 0.5 else int(round(5 * size_factor)), 2), "ruins", RUIN_NAMES),
            ("landmark", 3 if size_factor >= 0.5 else 2, "landmark", ("Pohon Raksasa Aeria", "Menara Kristal", "Patung Puncak Angin")),
        ]
        for kind, count, prefix, names in specs:
            existing.extend(self._select_one(kind, count, existing, prefix, names))
        # Stable ordering by kind then id makes downstream road building and
        # manifests reproducible even if selection internals change slightly.
        existing.sort(key=lambda site: (site.kind, site.id))
        seen_count = int(np.count_nonzero(self.grid.seen))
        metrics = {
            "grid_cells": float(self.grid.shape[0] * self.grid.shape[1]),
            "seen_fraction": seen_count / max(1, self.grid.shape[0] * self.grid.shape[1]),
            "site_count": float(len(existing)),
            "water_fraction": float(np.count_nonzero(self.grid.water & self.grid.seen) / max(1, seen_count)),
        }
        return SiteSelectionResult(existing, self.warnings, self.status, metrics)


def select_sites(
    grid: TerrainGrid, config: KingdomConfig, status: str = "selected_from_analysis",
    audit_grid: TerrainGrid | None = None,
) -> SiteSelectionResult:
    return SiteSelector(grid, config, status=status, audit_grid=audit_grid).select()


def save_sites(result: SiteSelectionResult, config: KingdomConfig, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result.to_dict(config), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination


def pending_sites(config: KingdomConfig, reason: str) -> SiteSelectionResult:
    """Create an honest pending result when no world analysis is available."""
    return SiteSelectionResult([], [reason], "pending_world_analysis", {"site_count": 0.0})
