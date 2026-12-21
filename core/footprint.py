"""Horizontal footprint geometry shared by selection, collision, and placement.

All rotations are multiples of 90 degrees, so a rotated rectangle remains
axis-aligned in Minecraft's X/Z grid.  Bounds are half-open: ``(min_x, min_z,
max_x, max_z)`` with max coordinates exclusive.  Thus two rectangles that only
touch at an edge do not overlap, while sharing a block does.

A site's X/Z value is a reference block, not necessarily the exact geometric
center of an even-sized module.  The lower corner is ``x - width // 2`` and
``z - depth // 2`` after rotation.  Placement and collision must use this same
convention; FAWE clipboard pivots still require an on-copy verification.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


Bounds = tuple[int, int, int, int]


def normalize_rotation(rotation: object) -> int:
    """Return a supported Y rotation in the range 0/90/180/270 degrees."""
    try:
        degrees = int(rotation)  # type: ignore[arg-type]
        if not isinstance(rotation, (str, bytes)) and degrees != rotation:
            raise ValueError("rotation is not an integer")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"invalid footprint rotation: {rotation!r}") from exc
    if degrees % 90 or degrees % 360 not in (0, 90, 180, 270):
        raise ValueError(f"footprint rotation must be a multiple of 90 degrees: {rotation!r}")
    return degrees % 360


def rotated_size(width: int, depth: int, rotation: object = 0) -> tuple[int, int]:
    """Return footprint dimensions after a supported Y rotation."""
    width, depth = int(width), int(depth)
    if width <= 0 or depth <= 0:
        raise ValueError("footprint dimensions must be positive")
    if normalize_rotation(rotation) in (90, 270):
        return depth, width
    return width, depth


def footprint_radius(width: int, depth: int) -> int:
    """Return a conservative circular radius covering every rectangle corner."""
    width, depth = int(width), int(depth)
    if width <= 0 or depth <= 0:
        raise ValueError("footprint dimensions must be positive")
    return max(1, math.ceil(math.hypot(width, depth) / 2))


def footprint_bounds(
    x: int, z: int, width: int, depth: int, rotation: object = 0,
) -> Bounds:
    """Return rotated, half-open X/Z bounds around a site reference block."""
    rotated_width, rotated_depth = rotated_size(width, depth, rotation)
    min_x = int(x) - rotated_width // 2
    min_z = int(z) - rotated_depth // 2
    return min_x, min_z, min_x + rotated_width, min_z + rotated_depth


def site_footprint_dimensions(site: Mapping[str, object]) -> tuple[int, int] | None:
    """Read unrotated width/depth metadata, returning ``None`` for old records."""
    footprint = site.get("footprint")
    if isinstance(footprint, Mapping):
        width, depth = footprint.get("width"), footprint.get("depth")
    elif isinstance(footprint, Sequence) and not isinstance(footprint, (str, bytes)):
        if len(footprint) != 2:
            raise ValueError("footprint sequence must contain width and depth")
        width, depth = footprint[0], footprint[1]
    else:
        return None
    if width is None or depth is None:
        return None
    return int(width), int(depth)


def site_bounds(site: Mapping[str, object]) -> Bounds:
    """Get exact rotated bounds, or conservative radius bounds for old records."""
    x, z = int(site["x"]), int(site["z"])  # type: ignore[arg-type]
    dimensions = site_footprint_dimensions(site)
    if dimensions is not None:
        width, depth = dimensions
        return footprint_bounds(x, z, width, depth, site.get("rotation", 0))
    radius = max(0, int(site.get("radius", 0)))  # type: ignore[arg-type]
    if radius == 0:
        return x, z, x + 1, z + 1
    # A square of half-side radius conservatively contains the old circular
    # radius representation.  Half-open bounds preserve the previous strict
    # ``dx < r1 + r2`` / ``dz < r1 + r2`` touching-edge behavior.
    return x - radius, z - radius, x + radius, z + radius


def has_exact_footprint(site: Mapping[str, object]) -> bool:
    return site_footprint_dimensions(site) is not None


def bounds_overlap(first: Bounds, second: Bounds) -> bool:
    """Return whether two half-open rectangles share at least one X/Z cell."""
    return (
        first[0] < second[2] and second[0] < first[2]
        and first[1] < second[3] and second[1] < first[3]
    )


def expand_bounds(bounds: Bounds, amount: int) -> Bounds:
    """Expand bounds by a block gap on every horizontal side."""
    amount = int(amount)
    if amount < 0:
        raise ValueError("bounds expansion cannot be negative")
    min_x, min_z, max_x, max_z = bounds
    return min_x - amount, min_z - amount, max_x + amount, max_z + amount
