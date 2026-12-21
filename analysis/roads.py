"""Slope/water-aware A* roads and fading trails for Aeria.

Roads are calculated on the same sampled terrain grid as site selection.  Water
is passable only at a high cost and is subsequently marked as a bridge segment;
callers must provide a real bridge module instead of treating water as land.
"""
from __future__ import annotations

import heapq
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from analysis.site_selection import Site
from core.config import KingdomConfig
from core.terrain_adapt import TerrainGrid

Point = tuple[int, int]


@dataclass
class Bridge:
    start: Point
    end: Point
    length: int
    block: str = "minecraft:stone_bricks"

    def to_dict(self) -> dict[str, object]:
        return {"start": self.start, "end": self.end, "length": self.length, "block": self.block}


@dataclass
class Road:
    id: str
    kind: str
    points: list[Point]
    width: int
    surface: str
    bridges: list[Bridge] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "kind": self.kind,
            "points": self.points,
            "width": self.width,
            "surface": self.surface,
            "bridges": [bridge.to_dict() for bridge in self.bridges],
            "metadata": self.metadata,
        }


def _nearest_seen(grid: TerrainGrid, point: Point) -> tuple[int, int]:
    cell = grid.world_to_grid(*point)
    if cell is not None and grid.seen[cell]:
        return cell
    if cell is None:
        cell = (
            min(grid.shape[0] - 1, max(0, (point[0] - grid.origin_x) // grid.sample_step)),
            min(grid.shape[1] - 1, max(0, (point[1] - grid.origin_z) // grid.sample_step)),
        )
    if grid.seen[cell]:
        return cell
    seen = np.argwhere(grid.seen)
    if not len(seen):
        raise ValueError("terrain grid has no seen cells")
    # Deterministic nearest seen cell; normally only needed at chunk edges.
    index = int(np.argmin((seen[:, 0] - cell[0]) ** 2 + (seen[:, 1] - cell[1]) ** 2))
    return int(seen[index, 0]), int(seen[index, 1])


def astar_path(grid: TerrainGrid, start: Point, end: Point, allow_water: bool = True, config: KingdomConfig | None = None) -> list[Point]:
    """Find an 8-connected path with slope, water, and forest penalties."""
    config = config or KingdomConfig()
    start_cell = _nearest_seen(grid, start)
    end_cell = _nearest_seen(grid, end)
    if start_cell == end_cell:
        return [grid.grid_to_world(*start_cell)]
    heights = grid.heights
    open_heap: list[tuple[float, float, tuple[int, int]]] = []
    counter = 0
    heapq.heappush(open_heap, (0.0, 0.0, start_cell))
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    cost_so_far: dict[tuple[int, int], float] = {start_cell: 0.0}
    closed: set[tuple[int, int]] = set()
    directions = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
                  (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2)))
    while open_heap:
        _, _, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        closed.add(current)
        if current == end_cell:
            cells = [current]
            while cells[-1] != start_cell:
                cells.append(came_from[cells[-1]])
            cells.reverse()
            return [grid.grid_to_world(*cell) for cell in cells]
        current_cost = cost_so_far[current]
        for dx, dz, distance_factor in directions:
            nx, nz = current[0] + dx, current[1] + dz
            if not (0 <= nx < grid.shape[0] and 0 <= nz < grid.shape[1]):
                continue
            if not grid.seen[nx, nz] or not np.isfinite(heights[nx, nz]):
                continue
            # Do not cut diagonal corners through two impassable cells.
            if dx and dz and (not grid.seen[current[0] + dx, current[1]] or not grid.seen[current[0], current[1] + dz]):
                continue
            is_water = bool(grid.water[nx, nz])
            if is_water and not allow_water:
                continue
            slope = abs(float(heights[nx, nz]) - float(heights[current[0], current[1]]))
            step_cost = distance_factor * grid.sample_step
            step_cost += slope * slope * 2.5
            step_cost += float(grid.trees[nx, nz]) * 4.0 if np.isfinite(grid.trees[nx, nz]) else 0.0
            if is_water:
                step_cost += 80.0 * grid.sample_step
            # A small edge penalty makes roads prefer the interior while still
            # allowing deliberate trails to leave the kingdom.
            wx, wz = grid.grid_to_world(nx, nz)
            if not config.contains_kingdom(wx, wz):
                step_cost += 2.0
            new_cost = current_cost + step_cost
            if new_cost < cost_so_far.get((nx, nz), math.inf):
                cost_so_far[(nx, nz)] = new_cost
                came_from[(nx, nz)] = current
                counter += 1
                heuristic = math.hypot(end_cell[0] - nx, end_cell[1] - nz) * grid.sample_step
                heapq.heappush(open_heap, (new_cost + heuristic, counter, (nx, nz)))
    raise ValueError(f"no route from {start} to {end}; terrain may be disconnected")


def find_bridges(grid: TerrainGrid, points: Sequence[Point]) -> list[Bridge]:
    """Group consecutive water samples into bridge requests, including dry banks."""
    if not points:
        return []
    ranges: list[tuple[int, int]] = []  # inclusive bank indices
    water_start: int | None = None
    for index, point in enumerate(points):
        cell = grid.world_to_grid(*point)
        is_water = cell is not None and bool(grid.water[cell])
        if is_water and water_start is None:
            water_start = index
        elif not is_water and water_start is not None:
            ranges.append((max(0, water_start - 1), min(len(points) - 1, index)))
            water_start = None
    if water_start is not None:
        ranges.append((max(0, water_start - 1), len(points) - 1))
    bridges: list[Bridge] = []
    for start_index, end_index in ranges:
        start, end = points[start_index], points[end_index]
        length = max(1, int(math.hypot(end[0] - start[0], end[1] - start[1])))
        bridges.append(Bridge(start, end, length))
    return bridges


def surface_for_point(point: Point, config: KingdomConfig, kind: str) -> str:
    """Choose a road material that fades naturally toward the wild edge."""
    x, z = point
    if not config.contains_kingdom(x, z):
        return "minecraft:dirt_path"
    edge_distance = min(x - config.min_x, config.max_x - 1 - x, z - config.min_z, config.max_z - 1 - z)
    if kind == "trail" or edge_distance < config.kingdom_size // 8:
        return "minecraft:dirt_path" if edge_distance > 16 else "minecraft:gravel"
    if kind == "highway":
        return "minecraft:cobblestone" if edge_distance > config.kingdom_size // 4 else "minecraft:gravel"
    return "minecraft:gravel"


def route_network(grid: TerrainGrid, sites: Sequence[Site], config: KingdomConfig) -> list[Road]:
    """Connect major sites to a capital-centered road hierarchy."""
    if not sites:
        return []
    capital = next((site for site in sites if site.kind == "capital"), sites[0])
    connectors = [site for site in sites if site.id != capital.id and site.kind in {
        "castle", "cathedral", "village", "windmill", "small_town", "fort", "landmark",
    }]
    # Watchtowers and ruins use the nearest already connected site, keeping the
    # network hierarchical instead of creating a hairball of roads.
    connectors.extend(site for site in sites if site.kind in {"watchtower", "ruins"})
    roads: list[Road] = []
    connected: list[Site] = [capital]
    for index, site in enumerate(connectors, start=1):
        if site.kind in {"watchtower", "ruins"} and connected:
            target = min(connected, key=lambda other: math.hypot(site.x - other.x, site.z - other.z))
        else:
            target = capital
        try:
            points = astar_path(grid, (target.x, target.z), (site.x, site.z), allow_water=True, config=config)
        except ValueError as exc:
            # Keep the failure visible in metadata rather than silently dropping
            # a requested connection.
            roads.append(Road(f"road-{index:03d}", "unreachable", [], 2, "minecraft:dirt_path", metadata={"error": str(exc), "from": target.id, "to": site.id}))
            continue
        if len(points) < 2:
            continue
        kind = "highway" if site.kind in {"capital", "castle", "cathedral", "small_town"} else ("trail" if site.kind in {"ruins", "watchtower"} else "road")
        width = 7 if kind == "highway" else (4 if kind == "road" else 2)
        bridges = find_bridges(grid, points)
        surfaces = [surface_for_point(point, config, kind) for point in points]
        # Use the dominant surface as the module default; individual points can
        # still be rendered with their fading material.
        surface = max(set(surfaces), key=surfaces.count) if surfaces else "minecraft:gravel"
        roads.append(Road(
            f"road-{index:03d}", kind, points, width, surface, bridges,
            {"from": target.id, "to": site.id, "point_surfaces": surfaces},
        ))
        connected.append(site)
    # A few trails deliberately continue beyond the kingdom into the margin.
    # They are requests for exploration, not world-border enforcement.
    for index, site in enumerate([s for s in sites if s.kind in {"watchtower", "ruins"}][:3], start=1):
        x, z = site.x, site.z
        direction = -1 if x < config.origin_x + config.kingdom_size // 2 else 1
        end = (x + direction * (config.margin // 2 + 32), z)
        try:
            points = astar_path(grid, (x, z), end, allow_water=True, config=config)
        except ValueError:
            continue
        roads.append(Road(f"trail-out-{index:02d}", "trail", points, 2, "minecraft:dirt_path", find_bridges(grid, points), {"from": site.id, "invitation": True}))
    return roads


def save_roads(roads: Sequence[Road], path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps({"roads": [road.to_dict() for road in roads]}, indent=2) + "\n", encoding="utf-8")
    return destination
