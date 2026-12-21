"""Stream-friendly block volume and Minecraft building primitives.

The volume uses local integer coordinates and a compact NumPy palette-index
array.  Modules are deliberately small enough to be pasted independently; the
world pipeline is expected to paste them one region/site at a time.
"""
from __future__ import annotations

import math
from collections.abc import Iterator
from typing import Iterable, Sequence

import numpy as np

from .blocks import block, face_block, format_block, parse_block, rotate_block

Vec3 = tuple[int, int, int]
AIR = "minecraft:air"


def _canonical(value: str) -> str:
    name, properties = parse_block(value)
    return format_block(name, properties)


def _vec(value: Sequence[int]) -> Vec3:
    if len(value) != 3:
        raise ValueError("a coordinate must contain exactly three values")
    return int(value[0]), int(value[1]), int(value[2])


class BlockVolume:
    """A dense local block volume with a reusable block-state palette.

    Coordinates are ``(x, y, z)`` and array axes have the same order.  Box
    endpoints are inclusive.  ``box`` instead takes a size, which is often
    more convenient for generators.
    """

    def __init__(self, size: Sequence[int], fill: str = AIR, origin: Sequence[int] = (0, 0, 0)) -> None:
        self.size = _vec(size)
        if any(dimension <= 0 for dimension in self.size):
            raise ValueError(f"volume dimensions must be positive, got {self.size}")
        self.origin = _vec(origin)
        initial = _canonical(fill)
        # Air always owns index zero so hollow boxes and bounding-box checks
        # remain correct even when a volume was initialized with another fill.
        self._palette: list[str] = [AIR]
        self._indices: dict[str, int] = {AIR: 0}
        self._data = np.zeros(self.size, dtype=np.int32)
        if initial != AIR:
            # Fill through the palette index directly; no per-block Python loop.
            self._data.fill(self._index(initial))

    @property
    def shape(self) -> tuple[int, int, int]:
        return self.size

    @property
    def palette(self) -> tuple[str, ...]:
        return tuple(self._palette)

    @property
    def data(self) -> np.ndarray:
        """Read-only-by-convention palette indices, shape (x, y, z)."""
        return self._data

    def _index(self, value: str) -> int:
        value = _canonical(value)
        index = self._indices.get(value)
        if index is None:
            index = len(self._palette)
            self._palette.append(value)
            self._indices[value] = index
        return index

    def _check(self, coordinate: Sequence[int]) -> Vec3:
        point = _vec(coordinate)
        if any(point[axis] < 0 or point[axis] >= self.size[axis] for axis in range(3)):
            raise IndexError(f"coordinate {point} outside volume {self.size}")
        return point

    def set(self, coordinate: Sequence[int], value: str) -> None:
        """Set one block, raising on out-of-bounds coordinates."""
        x, y, z = self._check(coordinate)
        self._data[x, y, z] = self._index(value)

    def get(self, coordinate: Sequence[int]) -> str:
        """Get one canonical block state."""
        x, y, z = self._check(coordinate)
        return self._palette[int(self._data[x, y, z])]

    def fill_box(self, start: Sequence[int], end: Sequence[int], value: str, hollow: bool = False) -> None:
        """Fill an inclusive box; hollow leaves a one-block air cavity."""
        a = _vec(start)
        b = _vec(end)
        low = tuple(min(a[i], b[i]) for i in range(3))
        high = tuple(max(a[i], b[i]) for i in range(3))
        for point in (low, high):
            self._check(point)
        index = self._index(value)
        slices = tuple(slice(low[i], high[i] + 1) for i in range(3))
        self._data[slices] = index
        if hollow:
            inner_low = tuple(low[i] + 1 for i in range(3))
            inner_high = tuple(high[i] - 1 for i in range(3))
            if all(inner_low[i] <= inner_high[i] for i in range(3)):
                inner_slices = tuple(slice(inner_low[i], inner_high[i] + 1) for i in range(3))
                self._data[inner_slices] = 0

    def box(self, x: int, y: int, z: int, sx: int, sy: int, sz: int, value: str, hollow: bool = False) -> None:
        """Fill a box by origin and positive size."""
        if min(sx, sy, sz) <= 0:
            raise ValueError("box sizes must be positive")
        self.fill_box((x, y, z), (x + sx - 1, y + sy - 1, z + sz - 1), value, hollow)

    def fill_cylinder(self, center: Sequence[int], radius: float, height: int, value: str, hollow: bool = False, axis: str = "y") -> None:
        """Fill a cylinder; ``center`` is the center of its base along ``axis``."""
        if radius < 0 or height <= 0 or axis not in {"x", "y", "z"}:
            raise ValueError("invalid cylinder parameters")
        x, y, z = _vec(center)
        axis_index = {"x": 0, "y": 1, "z": 2}[axis]
        other = [i for i in range(3) if i != axis_index]
        for offset in range(height):
            base = [x, y, z]
            base[axis_index] += offset
            for a in range(-math.ceil(radius), math.ceil(radius) + 1):
                for b in range(-math.ceil(radius), math.ceil(radius) + 1):
                    distance = math.hypot(a, b)
                    if distance > radius + 0.001:
                        continue
                    if hollow and distance < max(0.0, radius - 1.0):
                        continue
                    point = base.copy()
                    point[other[0]] += a
                    point[other[1]] += b
                    if all(0 <= point[i] < self.size[i] for i in range(3)):
                        self.set(point, value)

    def fill_sphere(self, center: Sequence[int], radius: float, value: str, hollow: bool = False) -> None:
        """Fill a sphere, optionally leaving a one-block hollow shell."""
        if radius < 0:
            raise ValueError("radius cannot be negative")
        x, y, z = _vec(center)
        r = int(math.ceil(radius))
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    d2 = dx * dx + dy * dy + dz * dz
                    if d2 > radius * radius + 0.001:
                        continue
                    if hollow and d2 < max(0.0, radius - 1.0) ** 2:
                        continue
                    point = (x + dx, y + dy, z + dz)
                    if all(0 <= point[i] < self.size[i] for i in range(3)):
                        self.set(point, value)

    def fill_dome(self, center: Sequence[int], radius: float, value: str, hollow: bool = False) -> None:
        """Fill the upper hemisphere of a sphere (a simple roof dome)."""
        x, y, z = _vec(center)
        r = int(math.ceil(radius))
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for dy in range(0, r + 1):
                    d2 = dx * dx + dy * dy + dz * dz
                    if d2 > radius * radius + 0.001:
                        continue
                    if hollow and d2 < max(0.0, radius - 1.0) ** 2:
                        continue
                    point = (x + dx, y + dy, z + dz)
                    if all(0 <= point[i] < self.size[i] for i in range(3)):
                        self.set(point, value)

    def line3d(self, start: Sequence[int], end: Sequence[int], value: str, thickness: int = 1) -> None:
        """Draw a 3D line using rounded interpolation and optional cube thickness."""
        a = _vec(start)
        b = _vec(end)
        if thickness <= 0:
            raise ValueError("thickness must be positive")
        steps = max(abs(b[i] - a[i]) for i in range(3))
        points: set[Vec3] = set()
        for step in range(steps + 1):
            t = step / steps if steps else 0.0
            point = tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))
            for dx in range(thickness):
                for dy in range(thickness):
                    for dz in range(thickness):
                        p = (point[0] + dx, point[1] + dy, point[2] + dz)
                        if all(0 <= p[i] < self.size[i] for i in range(3)):
                            points.add(p)
        for point in points:
            self.set(point, value)

    def ring(self, center: Sequence[int], radius: float, value: str, thickness: int = 1, axis: str = "y") -> None:
        """Draw a horizontal/vertical ring with a controllable thickness."""
        if radius <= 0 or thickness <= 0 or axis not in {"x", "y", "z"}:
            raise ValueError("invalid ring parameters")
        x, y, z = _vec(center)
        axis_index = {"x": 0, "y": 1, "z": 2}[axis]
        other = [i for i in range(3) if i != axis_index]
        r = int(math.ceil(radius))
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                distance = math.hypot(a, b)
                if distance > radius + 0.001 or distance < radius - thickness:
                    continue
                point = [x, y, z]
                point[other[0]] += a
                point[other[1]] += b
                if all(0 <= point[i] < self.size[i] for i in range(3)):
                    self.set(point, value)

    def stairs(self, start: Sequence[int], direction: str, length: int, value: str, rise: int = 1) -> None:
        """Place a straight stair flight; direction is north/east/south/west."""
        if length <= 0 or direction not in {"north", "east", "south", "west"}:
            raise ValueError("invalid stair parameters")
        x, y, z = _vec(start)
        delta = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[direction]
        for i in range(length):
            point = (x + delta[0] * i, y + i * rise, z + delta[1] * i)
            if all(0 <= point[j] < self.size[j] for j in range(3)):
                self.set(point, face_block(value, direction))

    def slab(self, coordinate: Sequence[int], value: str = "minecraft:oak_slab", top: bool = False) -> None:
        """Place a bottom or top slab with explicit waterlogged state."""
        self.set(coordinate, block(value, type="top" if top else "bottom", waterlogged="false"))

    def door(self, coordinate: Sequence[int], facing: str = "south", value: str = "minecraft:oak_door", hinge: str = "left") -> None:
        """Place a two-block door with valid lower and upper half states."""
        x, y, z = _vec(coordinate)
        common = dict(facing=facing, hinge=hinge, open="false", powered="false")
        self.set((x, y, z), block(value, half="lower", **common))
        self.set((x, y + 1, z), block(value, half="upper", **common))

    def trapdoor(self, coordinate: Sequence[int], facing: str = "south", value: str = "minecraft:oak_trapdoor", top: bool = False) -> None:
        """Place a closed trapdoor."""
        self.set(coordinate, block(value, facing=facing, half="top" if top else "bottom", open="false", powered="false", waterlogged="false"))

    def fence_line(self, start: Sequence[int], end: Sequence[int], value: str = "minecraft:oak_fence") -> None:
        """Place a fence line along a horizontal or vertical line."""
        self.line3d(start, end, value)

    def wall_line(self, start: Sequence[int], end: Sequence[int], value: str = "minecraft:cobblestone_wall") -> None:
        """Place a wall line and connect only to actual neighboring wall cells."""
        a, b = _vec(start), _vec(end)
        dx, dz = b[0] - a[0], b[2] - a[2]
        steps = max(abs(dx), abs(dz), abs(b[1] - a[1]))
        points = [
            tuple(int(round(a[j] + (b[j] - a[j]) * (i / steps if steps else 0.0))) for j in range(3))
            for i in range(steps + 1)
        ]
        for i, p in enumerate(points):
            if not all(0 <= p[j] < self.size[j] for j in range(3)):
                continue
            properties: dict[str, str] = {"up": "false"}
            neighbors = []
            if i:
                neighbors.append(points[i - 1])
            if i + 1 < len(points):
                neighbors.append(points[i + 1])
            for neighbor in neighbors:
                if neighbor[0] > p[0]:
                    properties["east"] = "low"
                elif neighbor[0] < p[0]:
                    properties["west"] = "low"
                if neighbor[2] > p[2]:
                    properties["south"] = "low"
                elif neighbor[2] < p[2]:
                    properties["north"] = "low"
            self.set(p, block(value, **properties))

    def window(self, start: Sequence[int], width: int = 2, height: int = 2, facing: str = "south", frame: str = "minecraft:oak_planks", glass: str = "minecraft:glass") -> None:
        """Place a window in a vertical plane.

        Compact 2×2 (or narrower) openings are entirely glass: a border on
        every cell would otherwise leave no glass at all. Larger openings use
        a frame around a glass interior.
        """
        if width < 2 or height < 2:
            raise ValueError("window needs at least 2×2 blocks")
        x, y, z = _vec(start)
        horizontal = (1, 0, 0) if facing in {"north", "south"} else (0, 0, 1)
        compact = width <= 2 or height <= 2
        for iy in range(height):
            for ix in range(width):
                p = (x + horizontal[0] * ix, y + iy, z + horizontal[2] * ix)
                border = not compact and (ix in {0, width - 1} or iy in {0, height - 1})
                if all(0 <= p[j] < self.size[j] for j in range(3)):
                    self.set(p, frame if border else glass)

    def arch(self, start: Sequence[int], width: int, height: int, facing: str = "south", value: str = "minecraft:stone_bricks") -> None:
        """Build a stepped arch with two pillars and an open center."""
        if width < 3 or height < 3:
            raise ValueError("arch needs width >= 3 and height >= 3")
        x, y, z = _vec(start)
        horizontal = (1, 0, 0) if facing in {"north", "south"} else (0, 0, 1)
        for side in (0, width - 1):
            for iy in range(height - 1):
                p = (x + horizontal[0] * side, y + iy, z + horizontal[2] * side)
                if all(0 <= p[j] < self.size[j] for j in range(3)):
                    self.set(p, value)
        for ix in range(width):
            lift = 0 if ix in {0, width - 1} else (1 if ix in {1, width - 2} else 2)
            p = (x + horizontal[0] * ix, y + height - 1 + lift, z + horizontal[2] * ix)
            if all(0 <= p[j] < self.size[j] for j in range(3)):
                self.set(p, value)

    def pitched_roof(self, start: Sequence[int], width: int, depth: int, value: str, ridge_axis: str = "z", overhang: int = 0) -> None:
        """Build a stepped gable roof with optional overhang.

        ``start`` is the lower corner.  For ``ridge_axis='z'`` the ridge runs
        along Z and the roof rises along X; for ``'x'`` the axes are swapped.
        """
        if width < 3 or depth < 1 or ridge_axis not in {"x", "z"} or overhang < 0:
            raise ValueError("invalid roof parameters")
        x, y, z = _vec(start)
        total_width, total_depth = width + 2 * overhang, depth + 2 * overhang
        span = total_width if ridge_axis == "z" else total_depth
        layers = (span + 1) // 2
        for layer in range(layers):
            # Fill the complete stepped layer.  Two disjoint edge strips would
            # leave an open slatted roof and would not shelter the interior.
            if ridge_axis == "z":
                left = x - overhang + layer
                right = x + width - 1 + overhang - layer
                if left > right:
                    break
                self.box(left, y + layer, z - overhang, right - left + 1, 1, total_depth, value)
            else:
                near = z - overhang + layer
                far = z + depth - 1 + overhang - layer
                if near > far:
                    break
                self.box(x - overhang, y + layer, near, total_width, 1, far - near + 1, value)

    def stepped_roof(self, start: Sequence[int], width: int, depth: int, value: str, layers: int = 8, ridge_axis: str = "z", hip: bool = False, overhang: int = 0) -> None:
        """Build a bounded stepped gable or hip roof without a huge roof mass.

        Unlike a tall generic gable, ``layers`` explicitly controls the roof
        height.  Each layer fills the remaining rectangle, so there are no
        accidental open strips in the roof surface.
        """
        if width < 3 or depth < 3 or layers < 1 or ridge_axis not in {"x", "z"} or overhang < 0:
            raise ValueError("invalid stepped roof parameters")
        x, y, z = _vec(start)
        for layer in range(layers):
            t = layer / max(1, layers - 1)
            inset_x = int(round((width / 2 - 1) * t)) if ridge_axis == "z" or hip else 0
            inset_z = int(round((depth / 2 - 1) * t)) if ridge_axis == "x" or hip else 0
            if hip:
                # Hip roofs taper on both horizontal axes.
                inset_x = int(round((width / 2 - 1) * t))
                inset_z = int(round((depth / 2 - 1) * t))
            sx = max(1, width + 2 * overhang - 2 * inset_x)
            sz = max(1, depth + 2 * overhang - 2 * inset_z)
            self.box(x - overhang + inset_x, y + layer, z - overhang + inset_z, sx, 1, sz, value)

    def tower(self, x: int, y: int, z: int, width: int, height: int, wall: str, trim: str, roof: str | None = None) -> None:
        """Build a hollow square tower with floors, corner trim, and optional roof."""
        if width < 3 or height < 3:
            raise ValueError("tower needs width >= 3 and height >= 3")
        self.box(x, y, z, width, height, width, wall, hollow=True)
        for xx in (x, x + width - 1):
            for zz in (z, z + width - 1):
                self.box(xx, y, zz, 1, height, 1, trim)
        for level in range(3, height, 4):
            self.box(x + 1, y + level, z + 1, width - 2, 1, width - 2, trim)
        if roof:
            self.pitched_roof((x - 1, y + height, z - 1), width + 2, width + 2, roof, ridge_axis="z")

    def battlements(self, x: int, y: int, z: int, width: int, depth: int, value: str) -> None:
        """Add alternating merlons around a rectangular parapet."""
        for xx in range(width):
            for zz in range(depth):
                if xx not in {0, width - 1} and zz not in {0, depth - 1}:
                    continue
                if (xx + zz) % 2 == 0:
                    self.set((x + xx, y, z + zz), value)

    def spiral_stairs(self, center: Sequence[int], radius: int, height: int, value: str, direction: int = 1) -> None:
        """Place a compact spiral stair around a vertical center."""
        if radius < 1 or height < 1:
            raise ValueError("invalid spiral stair parameters")
        x, y, z = _vec(center)
        for level in range(height):
            angle = direction * level * math.pi / 4
            xx = int(round(x + radius * math.cos(angle)))
            zz = int(round(z + radius * math.sin(angle)))
            if 0 <= xx < self.size[0] and 0 <= zz < self.size[2] and 0 <= y + level < self.size[1]:
                self.set((xx, y + level, zz), value)

    def bridge_arch(self, start: Sequence[int], length: int, width: int, value: str = "minecraft:stone_bricks", direction: str = "east") -> None:
        """Build a continuous arched deck with rails and supported end abutments.

        ``start`` is the deck level at both banks.  The deck rises toward the
        center; its underside is directly below it, so the arch slab cannot
        float separately from the walking surface.  The space below the
        raised center remains open for a river.
        """
        if length < 3 or width < 1 or direction not in {"north", "south", "east", "west"}:
            raise ValueError("invalid bridge parameters")
        x, y, z = _vec(start)
        horizontal = {
            "east": (1, 0, 0), "west": (-1, 0, 0),
            "south": (0, 0, 1), "north": (0, 0, -1),
        }[direction]
        cross = (0, 0, 1) if horizontal[0] else (1, 0, 0)
        arch_height = min(3, max(1, length // 12))

        def put(point: tuple[int, int, int]) -> None:
            if all(0 <= point[axis] < self.size[axis] for axis in range(3)):
                self.set(point, value)

        for i in range(length):
            lift = int(round(arch_height * math.sin(math.pi * i / max(1, length - 1))))
            deck_y = y + lift
            for j in range(width):
                base = (x + horizontal[0] * i + cross[0] * j, 0, z + horizontal[2] * i + cross[2] * j)
                put((base[0], deck_y, base[2]))
                put((base[0], deck_y - 1, base[2]))
            # Rails follow the arch instead of floating at a constant height.
            for j in (0, width - 1):
                put((x + horizontal[0] * i + cross[0] * j, deck_y + 1, z + horizontal[2] * i + cross[2] * j))
        # Solid bank abutments connect the end of the arch slab to the module's
        # foundation region.  The center remains open underneath.
        for i in (0, length - 1):
            for j in range(width):
                px = x + horizontal[0] * i + cross[0] * j
                pz = z + horizontal[2] * i + cross[2] * j
                for level in range(0, y):
                    put((px, level, pz))

    def rotate(self, turns: int = 1) -> "BlockVolume":
        """Return a clockwise quarter-turn rotation in the local X/Z plane."""
        turns %= 4
        if turns == 0:
            return self.copy()
        rotated_data = np.rot90(self._data, k=turns, axes=(0, 2))
        result = BlockVolume(tuple(rotated_data.shape), origin=self.origin)
        old_palette = self._palette
        new_palette: list[str] = []
        new_indices: dict[str, int] = {}
        old_to_new: list[int] = []
        for value in old_palette:
            rotated = _canonical(rotate_block(value, turns))
            index = new_indices.get(rotated)
            if index is None:
                index = len(new_palette)
                new_palette.append(rotated)
                new_indices[rotated] = index
            old_to_new.append(index)
        result._palette = new_palette
        result._indices = new_indices
        # Map each old palette index through its rotated block state before
        # rotating the coordinates.  This also handles duplicate rotated states.
        mapping = np.asarray(old_to_new, dtype=np.int32)
        result._data = mapping[np.rot90(self._data, k=turns, axes=(0, 2))]
        return result

    def blit(self, other: "BlockVolume", offset: Sequence[int] = (0, 0, 0), clip: bool = False) -> None:
        """Copy another module's non-air blocks into this volume.

        ``offset`` is in this volume's local coordinates.  By default an
        out-of-bounds block is an error; ``clip=True`` is useful for decorative
        edges but can hide layout mistakes, so generators should use the default.
        """
        ox, oy, oz = _vec(offset)
        for (x, y, z), value in other.iter_blocks():
            point = (x + ox, y + oy, z + oz)
            if not all(0 <= point[i] < self.size[i] for i in range(3)):
                if clip:
                    continue
                raise IndexError(f"blit block {point} outside destination {self.size}")
            self.set(point, value)

    def copy(self) -> "BlockVolume":
        result = BlockVolume(self.size, origin=self.origin)
        result._palette = self._palette.copy()
        result._indices = self._indices.copy()
        result._data = self._data.copy()
        return result

    def translate(self, dx: int = 0, dy: int = 0, dz: int = 0) -> "BlockVolume":
        result = self.copy()
        result.origin = (self.origin[0] + dx, self.origin[1] + dy, self.origin[2] + dz)
        return result

    def bounding_box(self) -> tuple[Vec3, Vec3] | None:
        """Return inclusive local min/max of non-air blocks, or ``None``."""
        coordinates = np.argwhere(self._data != 0)
        if not len(coordinates):
            return None
        low = tuple(int(v) for v in coordinates.min(axis=0))
        high = tuple(int(v) for v in coordinates.max(axis=0))
        return low, high

    def non_air_count(self) -> int:
        return int(np.count_nonzero(self._data))

    def iter_blocks(self) -> Iterator[tuple[Vec3, str]]:
        """Yield ``(local_coordinate, block_state)`` for non-air blocks."""
        for x, y, z in np.argwhere(self._data != 0):
            point = (int(x), int(y), int(z))
            yield point, self._palette[int(self._data[x, y, z])]
