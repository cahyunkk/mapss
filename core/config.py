"""Central configuration for the Aeria kingdom generator.

Coordinates are block coordinates in Minecraft's Java coordinate system.  The
configuration deliberately does not create a world border: the border is only
an analysis/build boundary, never a gameplay boundary.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class KingdomConfig:
    """Parameters shared by analysis, road finding, and module generation."""

    seed: int = 184729
    kingdom_size: int = 1024
    margin: int = 256
    origin_x: int = 0
    origin_z: int = 0
    minecraft_version: str = "1.21"
    data_version: int = 3953

    def __post_init__(self) -> None:
        if self.kingdom_size < 256 or self.kingdom_size > 2048:
            raise ValueError("kingdom_size must be between 256 and 2048")
        if self.margin < 0:
            raise ValueError("margin cannot be negative")
        if self.minecraft_version != "1.21":
            raise ValueError("this project currently targets Minecraft Java 1.21")
        if self.data_version != 3953:
            raise ValueError("Minecraft Java 1.21 uses DataVersion 3953")

    @property
    def min_x(self) -> int:
        return self.origin_x

    @property
    def min_z(self) -> int:
        return self.origin_z

    @property
    def max_x(self) -> int:
        """Exclusive maximum X of the kingdom, excluding the margin."""
        return self.origin_x + self.kingdom_size

    @property
    def max_z(self) -> int:
        """Exclusive maximum Z of the kingdom, excluding the margin."""
        return self.origin_z + self.kingdom_size

    @property
    def build_min_x(self) -> int:
        return self.origin_x - self.margin

    @property
    def build_min_z(self) -> int:
        return self.origin_z - self.margin

    @property
    def build_max_x(self) -> int:
        return self.max_x + self.margin

    @property
    def build_max_z(self) -> int:
        return self.max_z + self.margin

    def contains_kingdom(self, x: int, z: int) -> bool:
        """Return whether a horizontal coordinate is inside the kingdom."""
        return self.min_x <= x < self.max_x and self.min_z <= z < self.max_z

    def in_border_zone(self, x: int, z: int, width: int = 16) -> bool:
        """Return true in the untouched terrain transition zone.

        Builders must never edit this zone.  It is intentionally separate from
        ``margin``: the margin may contain invitation posts, while this zone
        is reserved for a byte-for-byte match with the base world.
        """
        if width < 0:
            raise ValueError("border zone width cannot be negative")
        return (
            self.min_x <= x < self.min_x + width
            or self.max_x - width <= x < self.max_x
            or self.min_z <= z < self.min_z + width
            or self.max_z - width <= z < self.max_z
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


DEFAULT_CONFIG = KingdomConfig()
