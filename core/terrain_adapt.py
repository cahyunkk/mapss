"""Local terrain adaptation helpers with explicit border protection.

No function in this module generates a kingdom-wide terrain.  A
:class:`TerrainEditor` works on a copy of a small analysis grid and records only
local site operations.  The original grid is never mutated.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

import numpy as np

from .noise import smoothstep


@dataclass
class TerrainGrid:
    """A horizontal terrain sample grid, indexed as ``[x, z]``."""

    heights: np.ndarray
    water: np.ndarray
    biomes: np.ndarray
    trees: np.ndarray
    origin_x: int = 0
    origin_z: int = 0
    sample_step: int = 1
    seen: np.ndarray | None = None

    def __post_init__(self) -> None:
        self.heights = np.asarray(self.heights, dtype=np.float32)
        self.water = np.asarray(self.water, dtype=bool)
        self.biomes = np.asarray(self.biomes)
        self.trees = np.asarray(self.trees, dtype=np.float32)
        if self.heights.ndim != 2:
            raise ValueError("heights must be a two-dimensional [x, z] array")
        expected = self.heights.shape
        for name, array in (("water", self.water), ("biomes", self.biomes), ("trees", self.trees)):
            if array.shape != expected:
                raise ValueError(f"{name} shape {array.shape} does not match heights {expected}")
        if self.seen is None:
            self.seen = np.ones(expected, dtype=bool)
        else:
            self.seen = np.asarray(self.seen, dtype=bool)
            if self.seen.shape != expected:
                raise ValueError("seen shape does not match heights")
        if self.sample_step <= 0:
            raise ValueError("sample_step must be positive")

    @property
    def shape(self) -> tuple[int, int]:
        return self.heights.shape

    def copy(self) -> "TerrainGrid":
        return TerrainGrid(
            self.heights.copy(), self.water.copy(), self.biomes.copy(), self.trees.copy(),
            self.origin_x, self.origin_z, self.sample_step, self.seen.copy(),
        )

    def world_to_grid(self, x: int, z: int) -> tuple[int, int] | None:
        gx = (x - self.origin_x) // self.sample_step
        gz = (z - self.origin_z) // self.sample_step
        if 0 <= gx < self.shape[0] and 0 <= gz < self.shape[1]:
            return gx, gz
        return None

    def grid_to_world(self, gx: int, gz: int) -> tuple[int, int]:
        return self.origin_x + gx * self.sample_step, self.origin_z + gz * self.sample_step


@dataclass(frozen=True)
class WallSegment:
    """A retaining-wall block requested by a local terrain operation."""

    x: int
    y: int
    z: int
    block: str


@dataclass
class TerrainEditor:
    """Record and apply local edits while preserving unmodified terrain."""

    grid: TerrainGrid
    protected: np.ndarray | None = None
    operations: list[str] = field(default_factory=list)
    walls: list[WallSegment] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.original = self.grid.copy()
        self.working = self.grid.copy()
        self.changed = np.zeros(self.grid.shape, dtype=bool)
        if self.protected is None:
            self.protected = np.zeros(self.grid.shape, dtype=bool)
        else:
            self.protected = np.asarray(self.protected, dtype=bool)
            if self.protected.shape != self.grid.shape:
                raise ValueError("protected mask shape does not match terrain")

    def _cells(self, center: tuple[int, int], radius: float) -> list[tuple[int, int]]:
        if radius < 0:
            raise ValueError("radius cannot be negative")
        cx = (center[0] - self.working.origin_x) / self.working.sample_step
        cz = (center[1] - self.working.origin_z) / self.working.sample_step
        r = radius / self.working.sample_step
        result: list[tuple[int, int]] = []
        for gx in range(max(0, int(np.floor(cx - r))), min(self.working.shape[0], int(np.ceil(cx + r)) + 1)):
            for gz in range(max(0, int(np.floor(cz - r))), min(self.working.shape[1], int(np.ceil(cz + r)) + 1)):
                wx, wz = self.working.grid_to_world(gx, gz)
                if (wx - center[0]) ** 2 + (wz - center[1]) ** 2 <= radius * radius + 1e-6:
                    result.append((gx, gz))
        return result

    def _editable(self, gx: int, gz: int) -> bool:
        return bool(self.working.seen[gx, gz] and not self.protected[gx, gz])

    def clear_site(self, center: tuple[int, int], radius: float) -> int:
        """Clear vegetation only inside a site; return number of cleared cells."""
        count = 0
        for gx, gz in self._cells(center, radius):
            if not self._editable(gx, gz):
                continue
            if self.working.trees[gx, gz] > 0:
                self.working.trees[gx, gz] = 0
                self.changed[gx, gz] = True
                count += 1
        self.operations.append(f"clear_site:{center}:{radius}")
        return count

    def foundation(self, center: tuple[int, int], radius: float, target_height: float | None = None, blend: float = 4.0) -> float:
        """Create a local foundation and smoothly blend its outer edge.

        The target defaults to the median of seen, non-water cells in the site.
        No cell outside ``radius + blend`` is touched, and protected cells are
        always skipped.
        """
        if blend < 0:
            raise ValueError("blend cannot be negative")
        cells = self._cells(center, radius + blend)
        if not cells:
            raise ValueError("foundation site is outside the analysis grid")
        inner = self._cells(center, radius)
        valid = [(gx, gz) for gx, gz in inner if self._editable(gx, gz) and not self.working.water[gx, gz]]
        if target_height is None:
            if not valid:
                raise ValueError("cannot infer foundation height from water/unseen cells")
            target_height = float(np.median([self.working.heights[gx, gz] for gx, gz in valid]))
        for gx, gz in cells:
            if not self._editable(gx, gz):
                continue
            wx, wz = self.working.grid_to_world(gx, gz)
            distance = float(np.hypot(wx - center[0], wz - center[1]))
            if distance <= radius:
                factor = 1.0
            else:
                factor = 1.0 - smoothstep(radius, radius + blend, distance) if blend else 0.0
            if factor <= 0:
                continue
            old = float(self.working.heights[gx, gz])
            self.working.heights[gx, gz] = old + (float(target_height) - old) * factor
            self.changed[gx, gz] = True
        self.operations.append(f"foundation:{center}:{radius}:{target_height}")
        return float(target_height)

    def retaining_wall(self, center: tuple[int, int], radius: float, height: int = 3, block: str = "minecraft:cobblestone_wall") -> list[WallSegment]:
        """Request a ring of retaining-wall blocks at the local site edge."""
        if height < 0:
            raise ValueError("wall height cannot be negative")
        made: list[WallSegment] = []
        for gx, gz in self._cells(center, radius):
            if not self._editable(gx, gz):
                continue
            wx, wz = self.working.grid_to_world(gx, gz)
            distance = float(np.hypot(wx - center[0], wz - center[1]))
            if distance < max(0.0, radius - self.working.sample_step):
                continue
            ground = int(round(float(self.working.heights[gx, gz])))
            for level in range(height):
                made.append(WallSegment(wx, ground + level, wz, block))
        self.walls.extend(made)
        self.operations.append(f"retaining_wall:{center}:{radius}:{height}")
        return made

    def terrace(self, center: tuple[int, int], radius: float, levels: int = 3, step_height: int = 2) -> None:
        """Make a small stepped terrace, never a kingdom-wide flattening."""
        if levels < 1 or step_height < 0:
            raise ValueError("invalid terrace parameters")
        cells = self._cells(center, radius)
        if not cells:
            return
        heights = [float(self.working.heights[gx, gz]) for gx, gz in cells if self._editable(gx, gz)]
        if not heights:
            return
        base = float(np.min(heights))
        for gx, gz in cells:
            if not self._editable(gx, gz):
                continue
            wx, wz = self.working.grid_to_world(gx, gz)
            distance = float(np.hypot(wx - center[0], wz - center[1]))
            level = min(levels - 1, int(distance / max(1.0, radius / levels)))
            target = base + level * step_height
            self.working.heights[gx, gz] = target
            self.changed[gx, gz] = True
        self.operations.append(f"terrace:{center}:{radius}:{levels}")

    def blend_edges(self, center: tuple[int, int], radius: float, blend: float = 8.0) -> None:
        """Smooth only the transition ring between a site and natural terrain."""
        if blend <= 0:
            return
        cells = self._cells(center, radius + blend)
        for gx, gz in cells:
            if not self._editable(gx, gz):
                continue
            wx, wz = self.working.grid_to_world(gx, gz)
            distance = float(np.hypot(wx - center[0], wz - center[1]))
            if distance <= radius:
                continue
            factor = 1.0 - smoothstep(radius, radius + blend, distance)
            # A small local Laplacian-like average avoids a hard cut while
            # retaining the original height at the outside of the ring.
            neighbours: list[float] = []
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, nz = gx + dx, gz + dz
                if 0 <= nx < self.working.shape[0] and 0 <= nz < self.working.shape[1] and self.working.seen[nx, nz]:
                    neighbours.append(float(self.original.heights[nx, nz]))
            if neighbours:
                average = float(np.mean(neighbours))
                self.working.heights[gx, gz] = self.working.heights[gx, gz] * (1 - factor * 0.35) + average * factor * 0.35
                self.changed[gx, gz] = True
        self.operations.append(f"blend_edges:{center}:{radius}:{blend}")

    def assert_protected_unchanged(self) -> None:
        """Fail if any protected height, water, biome, or tree sample changed."""
        for name in ("heights", "water", "biomes", "trees"):
            before = getattr(self.original, name)
            after = getattr(self.working, name)
            if not np.array_equal(before[self.protected], after[self.protected]):
                raise AssertionError(f"protected terrain changed in {name}")

    def apply(self) -> TerrainGrid:
        """Return the edited copy; callers still need a separate world writer."""
        self.assert_protected_unchanged()
        return self.working.copy()


def protected_border_mask(grid: TerrainGrid, min_x: int, max_x: int, min_z: int, max_z: int, width: int = 16) -> np.ndarray:
    """Create a mask for the kingdom's untouched outer transition zone."""
    if width < 0:
        raise ValueError("border width cannot be negative")
    mask = np.zeros(grid.shape, dtype=bool)
    for gx in range(grid.shape[0]):
        x, _ = grid.grid_to_world(gx, 0)
        if (min_x <= x < min_x + width) or (max_x - width <= x < max_x):
            mask[gx, :] = True
    for gz in range(grid.shape[1]):
        _, z = grid.grid_to_world(0, gz)
        if (min_z <= z < min_z + width) or (max_z - width <= z < max_z):
            mask[:, gz] = True
    return mask


# Functional wrappers keep the helper API convenient for small scripts.
def clear_site(editor: TerrainEditor, center: tuple[int, int], radius: float) -> int:
    return editor.clear_site(center, radius)


def foundation(editor: TerrainEditor, center: tuple[int, int], radius: float, **kwargs: object) -> float:
    return editor.foundation(center, radius, **kwargs)  # type: ignore[arg-type]


def retaining_wall(editor: TerrainEditor, center: tuple[int, int], radius: float, **kwargs: object) -> list[WallSegment]:
    return editor.retaining_wall(center, radius, **kwargs)  # type: ignore[arg-type]


def terrace(editor: TerrainEditor, center: tuple[int, int], radius: float, **kwargs: object) -> None:
    editor.terrace(center, radius, **kwargs)  # type: ignore[arg-type]


def blend_edges(editor: TerrainEditor, center: tuple[int, int], radius: float, **kwargs: object) -> None:
    editor.blend_edges(center, radius, **kwargs)  # type: ignore[arg-type]
