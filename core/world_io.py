"""Read-only Minecraft Java 1.21 Anvil/region and level.dat access.

This module intentionally has no world-writing API.  It reads one chunk at a
time, supports gzip/zlib/uncompressed Anvil payloads, and decodes the padded
paletted-container format used since Java 1.16.  Direct writes to an existing
world require a separate, tested implementation and a copy of the base world.
"""
from __future__ import annotations

import gzip
import io
import math
import re
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import nbtlib
import numpy as np
from nbtlib import Compound

from .blocks import format_block, normalize_name, parse_block


class AnvilError(RuntimeError):
    """Raised for malformed or unsupported region/chunk data."""


def decode_packed_indices(data: object, count: int, bits: int) -> np.ndarray:
    """Decode padded, non-crossing palette indices from signed NBT longs.

    Since Java 1.16 an entry never spans two longs.  The first entry occupies
    the least-significant bits of each long; unused high bits are padding.
    """
    if count < 0 or bits < 0 or bits > 64:
        raise ValueError("invalid packed-array dimensions")
    if bits == 0:
        return np.zeros(count, dtype=np.uint32)
    longs = np.asarray(data, dtype=np.int64).astype(np.uint64)
    per_long = 64 // bits
    if per_long < 1:
        raise ValueError("bits per entry is too large")
    expected = (count + per_long - 1) // per_long
    if len(longs) < expected:
        raise AnvilError(f"packed array has {len(longs)} longs; expected at least {expected}")
    mask = (1 << bits) - 1 if bits < 64 else (1 << 64) - 1
    entries = np.arange(count, dtype=np.uint64)
    long_indices = entries // np.uint64(per_long)
    shifts = (entries % np.uint64(per_long)) * np.uint64(bits)
    result = (longs[long_indices] >> shifts) & np.uint64(mask)
    return result.astype(np.uint32)


def _bits_for_palette(size: int, minimum: int = 0) -> int:
    if size <= 1:
        return 0
    return max(minimum, int(math.ceil(math.log2(size))))


def _palette_name(entry: object) -> str:
    """Read both current ``id`` and older ``Name`` palette representations."""
    if isinstance(entry, str):
        if "[" in entry:
            name, properties = parse_block(entry)
            return format_block(name, properties)
        return normalize_name(entry)
    if not isinstance(entry, Compound):
        raise AnvilError(f"unsupported palette entry type: {type(entry).__name__}")
    raw_name = entry.get("id", entry.get("Name"))
    if raw_name is None:
        raise AnvilError("palette entry has neither id nor Name")
    name = normalize_name(str(raw_name))
    properties = entry.get("properties", {})
    if properties:
        values = {str(key): str(value) for key, value in properties.items()}
        return format_block(name, values)
    return name


def _biome_name(entry: object) -> str:
    if isinstance(entry, str):
        return normalize_name(entry)
    if isinstance(entry, Compound):
        raw = entry.get("Name", entry.get("id"))
        if raw is not None:
            return normalize_name(str(raw))
    raise AnvilError("unsupported biome palette entry")


def chunk_status(chunk: Compound) -> str:
    """Return the chunk status from current and legacy NBT key spellings.

    Java 1.21 writes ``Status`` (capital S), while some older fixtures and
    third-party tools use ``status``.  Both spellings occur in the project's
    test data, so normalizing here avoids silently treating real chunks as
    unknown.
    """
    return str(chunk.get("Status", chunk.get("status", "")))


def is_full_chunk(chunk: Compound) -> bool:
    """Whether a chunk contains the completed terrain needed for analysis."""
    return chunk_status(chunk) in {"minecraft:full", "full"}


def _sections(chunk: Compound) -> list[Compound]:
    sections = chunk.get("sections", [])
    return list(sections)


def _section_y(section: Compound) -> int:
    return int(section.get("Y", 0))


def _infer_heightmap_bits(long_count: int) -> int:
    """Infer the usual 9-bit heightmap packing from its long-array length."""
    candidates: list[int] = []
    for bits in range(9, 17):
        per_long = 64 // bits
        if per_long and (256 + per_long - 1) // per_long == long_count:
            candidates.append(bits)
    if 9 in candidates:
        return 9
    if len(candidates) == 1:
        return candidates[0]
    raise AnvilError(f"cannot infer heightmap bit width from {long_count} longs")


def chunk_heightmap(chunk: Compound, name: str = "WORLD_SURFACE") -> np.ndarray:
    """Return a 16×16 ``[x, z]`` heightmap in block Y coordinates.

    Java stores a count relative to the chunk's minimum section Y.  A raw value
    of zero denotes an empty column; therefore actual Y is ``raw + min_y - 1``.
    """
    heightmaps = chunk.get("Heightmaps")
    if not isinstance(heightmaps, Compound) or name not in heightmaps:
        raise AnvilError(f"chunk has no {name} heightmap")
    packed = heightmaps[name]
    bits = _infer_heightmap_bits(len(packed))
    raw = decode_packed_indices(packed, 256, bits)
    min_y = int(chunk.get("yPos", -4)) * 16
    heights = raw.astype(np.float32) + np.float32(min_y - 1)
    # Flat heightmap order is x + z*16; transpose to the project's [x, z].
    return heights.reshape(16, 16).T.copy()


def chunk_biomes(chunk: Compound) -> np.ndarray:
    """Read the highest available biome section as a 16×16 ``[x, z]`` grid."""
    result = np.full((16, 16), "", dtype=object)
    sections = sorted(_sections(chunk), key=_section_y, reverse=True)
    for section in sections:
        container = section.get("biomes")
        if not isinstance(container, Compound):
            continue
        palette = list(container.get("palette", []))
        if not palette:
            continue
        names = [_biome_name(entry) for entry in palette]
        bits = _bits_for_palette(len(names))
        if "data" in container:
            indices = decode_packed_indices(container["data"], 64, bits)
        else:
            indices = np.zeros(64, dtype=np.uint32)
        # Biome cells are 4×4×4.  Use the top cell of this section; x is
        # fastest, then z, then y.  Usually all vertical sections agree.
        for z in range(4):
            for x in range(4):
                index = x + z * 4 + 3 * 16
                palette_index = int(indices[index]) if index < len(indices) else 0
                if palette_index >= len(names):
                    raise AnvilError("biome data references a missing palette entry")
                biome = names[palette_index]
                result[x * 4:(x + 1) * 4, z * 4:(z + 1) * 4] = biome
        if np.any(result != ""):
            break
    return result


# Blocks which should not be mistaken for ground when estimating a build site.
_VEGETATION = frozenset(
    {
        "minecraft:air", "minecraft:cave_air", "minecraft:void_air", "minecraft:water",
        "minecraft:bubble_column", "minecraft:leaves", "minecraft:oak_leaves",
        "minecraft:spruce_leaves", "minecraft:birch_leaves", "minecraft:dark_oak_leaves",
        "minecraft:mangrove_leaves", "minecraft:cherry_leaves", "minecraft:azalea_leaves",
        "minecraft:flowering_azalea_leaves", "minecraft:oak_log", "minecraft:spruce_log",
        "minecraft:birch_log", "minecraft:dark_oak_log", "minecraft:mangrove_log",
        "minecraft:cherry_log", "minecraft:fern", "minecraft:short_grass", "minecraft:grass",
        "minecraft:dead_bush", "minecraft:sunflower", "minecraft:lilac", "minecraft:rose_bush",
        "minecraft:peony", "minecraft:dandelion", "minecraft:poppy", "minecraft:blue_orchid",
        "minecraft:allium", "minecraft:azure_bluet", "minecraft:red_tulip",
        "minecraft:orange_tulip", "minecraft:white_tulip", "minecraft:pink_tulip",
        "minecraft:oxeye_daisy", "minecraft:cornflower", "minecraft:lily_of_the_valley",
        "minecraft:wheat", "minecraft:carrots", "minecraft:potatoes", "minecraft:beetroots",
        "minecraft:sugar_cane", "minecraft:bamboo", "minecraft:vine", "minecraft:lily_pad",
        "minecraft:seagrass", "minecraft:kelp", "minecraft:kelp_plant", "minecraft:snow",
    }
)
_TREE_BLOCKS = frozenset(
    {
        "minecraft:oak_log", "minecraft:spruce_log", "minecraft:birch_log",
        "minecraft:dark_oak_log", "minecraft:mangrove_log", "minecraft:cherry_log",
        "minecraft:oak_leaves", "minecraft:spruce_leaves", "minecraft:birch_leaves",
        "minecraft:dark_oak_leaves", "minecraft:mangrove_leaves", "minecraft:cherry_leaves",
        "minecraft:azalea_leaves", "minecraft:flowering_azalea_leaves",
    }
)


def chunk_columns(chunk: Compound) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Decode a chunk into ground heights, surface-water mask, and tree density.

    This is the detailed path used by world analysis.  It processes one chunk
    section at a time and uses NumPy masks rather than retaining the full world.
    The returned arrays are indexed ``[x, z]``.
    """
    min_y = int(chunk.get("yPos", -4)) * 16
    empty = np.float32(min_y - 1)
    ground = np.full((16, 16), empty, dtype=np.float32)
    water_top = np.full((16, 16), empty, dtype=np.float32)
    tree_columns = np.zeros((16, 16), dtype=bool)
    for section in _sections(chunk):
        container = section.get("block_states")
        if not isinstance(container, Compound):
            continue
        palette = list(container.get("palette", []))
        if not palette:
            continue
        names = [_palette_name(entry) for entry in palette]
        bits = _bits_for_palette(len(names), minimum=4)
        if "data" in container:
            indices = decode_packed_indices(container["data"], 4096, bits)
        else:
            indices = np.zeros(4096, dtype=np.uint32)
        if np.any(indices >= len(names)):
            raise AnvilError("block data references a missing palette entry")
        # Flat order is x + z*16 + y*256 -> [y, z, x] -> [x, y, z].
        # Build masks through a small palette lookup instead of calling
        # np.isin on an object array of block names; the latter is extremely
        # slow for large worlds and allocates a temporary object array.
        def block_mask(selected: frozenset[str] | set[str] | tuple[str, ...]) -> np.ndarray:
            lookup = np.zeros(len(names), dtype=bool)
            for palette_index, name in enumerate(names):
                if name in selected:
                    lookup[palette_index] = True
            return lookup[indices].reshape(16, 16, 16).transpose(2, 0, 1)

        section_y = _section_y(section) * 16
        # Work on [x, y, z] masks and reduce the Y axis directly.  This is
        # equivalent to the former per-name argwhere loop, but avoids rescanning
        # all 4,096 blocks once for every palette entry in large worlds.
        y_values = np.arange(16, dtype=np.float32)[None, :, None] + section_y
        air_mask = block_mask({"minecraft:air", "minecraft:cave_air", "minecraft:void_air"})
        tree_mask = block_mask(_TREE_BLOCKS)
        water_mask = block_mask({"minecraft:water", "minecraft:bubble_column"})
        vegetation_mask = block_mask(_VEGETATION)
        if np.any(tree_mask):
            tree_columns |= np.any(tree_mask, axis=1)
        if np.any(water_mask):
            water_top = np.maximum(water_top, np.max(np.where(water_mask, y_values, empty), axis=1))
        ground_mask = ~(air_mask | water_mask | vegetation_mask)
        if np.any(ground_mask):
            ground = np.maximum(ground, np.max(np.where(ground_mask, y_values, empty), axis=1))
    heights = np.maximum(ground, water_top)
    water = (water_top > empty) & (water_top >= ground)
    tree_density = tree_columns.astype(np.float32) / 256.0
    return heights.astype(np.float32), water, tree_density


@dataclass
class ChunkAnalysis:
    """Small per-chunk analysis result; no whole-world array is retained."""

    chunk_x: int
    chunk_z: int
    heights: np.ndarray
    water: np.ndarray
    biomes: np.ndarray
    tree_density: np.ndarray
    data_version: int
    status: str = ""


def analyze_chunk(chunk: Compound, detailed: bool = True) -> ChunkAnalysis:
    """Analyze one NBT chunk, using heightmaps or detailed block columns."""
    data_version = int(chunk.get("DataVersion", 0))
    if data_version != 3953:
        raise AnvilError(f"expected Java 1.21 DataVersion 3953, got {data_version}")
    biomes = chunk_biomes(chunk)
    if detailed:
        heights, water, trees = chunk_columns(chunk)
    else:
        heights = chunk_heightmap(chunk)
        water = np.zeros((16, 16), dtype=bool)
        trees = np.full((16, 16), np.nan, dtype=np.float32)
    return ChunkAnalysis(
        int(chunk.get("xPos", 0)), int(chunk.get("zPos", 0)), heights, water,
        biomes, trees, data_version, chunk_status(chunk),
    )


class RegionFile:
    """One Anvil ``.mca`` file with lazy chunk reads."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        match = re.fullmatch(r"r\.(-?\d+)\.(-?\d+)\.mca", self.path.name)
        if not match:
            raise AnvilError(f"invalid region filename: {self.path.name}")
        self.region_x, self.region_z = (int(value) for value in match.groups())
        self.data = self.path.read_bytes()
        if len(self.data) < 8192:
            raise AnvilError(f"region file is shorter than its header: {self.path}")
        self.header = self.data[:8192]

    def _location(self, local_x: int, local_z: int) -> tuple[int, int]:
        if not (0 <= local_x < 32 and 0 <= local_z < 32):
            raise ValueError("local chunk coordinates must be in 0..31")
        index = local_x + local_z * 32
        entry = self.header[index * 4:index * 4 + 4]
        sector = int.from_bytes(entry[:3], "big")
        sectors = entry[3]
        return sector, sectors

    def read_chunk(self, local_x: int, local_z: int) -> Compound | None:
        """Read one local chunk, returning ``None`` for an empty location."""
        sector, sectors = self._location(local_x, local_z)
        if sector == 0 or sectors == 0:
            return None
        start = sector * 4096
        if start + 5 > len(self.data):
            raise AnvilError(f"chunk location points outside {self.path}")
        length = struct.unpack(">I", self.data[start:start + 4])[0]
        if length < 1 or start + 4 + length > len(self.data):
            raise AnvilError(f"invalid chunk length in {self.path}")
        compression = self.data[start + 4]
        payload = self.data[start + 5:start + 4 + length]
        try:
            if compression == 1:
                payload = gzip.decompress(payload)
            elif compression == 2:
                payload = zlib.decompress(payload)
            elif compression == 3:
                pass
            elif compression == 4:
                raise AnvilError("LZ4-compressed chunks are not supported by this reader")
            else:
                raise AnvilError(f"unknown Anvil compression type {compression}")
            root = nbtlib.File.parse(io.BytesIO(payload))
        except AnvilError:
            raise
        except Exception as exc:
            raise AnvilError(f"cannot decompress/parse chunk in {self.path}: {exc}") from exc
        if not isinstance(root, Compound):
            raise AnvilError("chunk root is not an NBT compound")
        return root

    def iter_chunks(self, bounds: tuple[int, int, int, int] | None = None) -> Iterator[tuple[int, int, Compound]]:
        """Yield chunks lazily, optionally restricted to ``(min_cx, min_cz, max_cx, max_cz)``."""
        for local_z in range(32):
            for local_x in range(32):
                absolute_x = self.region_x * 32 + local_x
                absolute_z = self.region_z * 32 + local_z
                if bounds is not None:
                    min_cx, min_cz, max_cx, max_cz = bounds
                    if not (min_cx <= absolute_x <= max_cx and min_cz <= absolute_z <= max_cz):
                        continue
                root = self.read_chunk(local_x, local_z)
                if root is not None:
                    yield absolute_x, absolute_z, root


class WorldReader:
    """Streaming facade over a world's ``region`` directory."""

    def __init__(self, world_path: str | Path) -> None:
        self.world_path = Path(world_path)
        self.region_path = self.world_path / "region"
        if not self.region_path.is_dir():
            raise AnvilError(f"world has no region directory: {self.region_path}")

    def region_files(self) -> list[Path]:
        return sorted(self.region_path.glob("r.*.*.mca"))

    def iter_chunks(self, bounds: tuple[int, int, int, int] | None = None) -> Iterator[tuple[int, int, Compound]]:
        for path in self.region_files():
            yield from RegionFile(path).iter_chunks(bounds=bounds)

    def iter_analysis(self, detailed: bool = True, bounds: tuple[int, int, int, int] | None = None) -> Iterator[ChunkAnalysis]:
        for _, _, chunk in self.iter_chunks(bounds=bounds):
            yield analyze_chunk(chunk, detailed=detailed)


def read_level_dat(world_path: str | Path) -> Compound:
    """Read and return the ``Data`` compound from ``level.dat``."""
    path = Path(world_path) / "level.dat"
    if not path.exists():
        raise AnvilError(f"missing level.dat: {path}")
    root = nbtlib.load(path, gzipped=True)
    data = root.get("Data")
    if not isinstance(data, Compound):
        raise AnvilError("level.dat has no Data compound")
    return data


def find_world_border_tags(value: object, path: str = "") -> list[str]:
    """Find explicit WorldBorder tags without confusing unrelated 'border' keys."""
    found: list[str] = []
    if isinstance(value, Compound):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            if str(key).lower().replace("_", "") == "worldborder":
                found.append(child_path)
            found.extend(find_world_border_tags(child, child_path))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            found.extend(find_world_border_tags(child, f"{path}[{index}]"))
    return found


# Vanilla writes these tags even when no custom world border was created.
# Comparing values is therefore more accurate than looking for a WorldBorder
# compound, which normal level.dat files do not contain.
WORLD_BORDER_DEFAULTS: dict[str, float] = {
    "BorderCenterX": 0.0,
    "BorderCenterZ": 0.0,
    "BorderSize": 59_999_968.0,
    "BorderSizeLerpTime": 0.0,
    "BorderSizeLerpTarget": 59_999_968.0,
    "BorderSafeZone": 5.0,
    "BorderDamagePerBlock": 0.2,
    "BorderWarningBlocks": 5.0,
    "BorderWarningTime": 15.0,
}


def world_border_state(level: Compound) -> dict[str, object]:
    """Classify vanilla default, custom, or unavailable border metadata."""
    tags = find_world_border_tags(level)
    present = {key: level[key] for key in WORLD_BORDER_DEFAULTS if key in level}
    non_default: list[str] = []
    for key, raw in present.items():
        try:
            differs = float(raw) != WORLD_BORDER_DEFAULTS[key]
        except (TypeError, ValueError):
            differs = True
        if differs:
            non_default.append(key)
    custom = bool(tags) or bool(non_default)
    status = "custom" if custom else ("default" if present else "unverified")
    return {
        "status": status,
        "custom": custom,
        "tags": tags,
        "non_default": non_default,
        "present": sorted(present),
    }
