"""Sponge Schematic v2 reader/writer for Minecraft Java 1.21.

The implementation follows the public Sponge specification: gzip NBT, root
name ``Schematic``, palette-index varints, and block order ``x + z*Width +
y*Width*Length``.  It intentionally writes no entities or block entities;
buildings are plain vanilla blocks.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import nbtlib
import numpy as np
from nbtlib import ByteArray, Compound, Int, IntArray, List, Long, Short, String

from .blocks import parse_block
from .builder import AIR, BlockVolume

SCHEMATIC_VERSION = 2
DEFAULT_DATA_VERSION = 3953


def encode_varint(value: int) -> bytes:
    """Encode a non-negative 32-bit palette index as an unsigned varint."""
    if value < 0 or value > 0xFFFFFFFF:
        raise ValueError("varint value must be an unsigned 32-bit integer")
    encoded = bytearray()
    while True:
        current = value & 0x7F
        value >>= 7
        if value:
            encoded.append(current | 0x80)
        else:
            encoded.append(current)
            return bytes(encoded)


def decode_varints(data: bytes, expected: int | None = None) -> list[int]:
    """Decode unsigned varints and optionally require an exact entry count."""
    result: list[int] = []
    value = 0
    shift = 0
    for raw in data:
        byte = raw & 0xFF
        if shift >= 35 or (shift == 28 and byte > 0x0F):
            raise ValueError("varint exceeds an unsigned 32-bit palette index")
        value |= (byte & 0x7F) << shift
        if byte & 0x80:
            shift += 7
            if shift > 28:
                raise ValueError("varint is too long")
        else:
            result.append(value)
            value = 0
            shift = 0
            if expected is not None and len(result) > expected:
                raise ValueError("BlockData contains more entries than the volume")
    if shift:
        raise ValueError("truncated varint in BlockData")
    if expected is not None and len(result) != expected:
        raise ValueError(f"expected {expected} palette indices, decoded {len(result)}")
    return result


def _bytes_tag(tag: object) -> bytes:
    array = np.asarray(tag, dtype=np.int64)
    return (array & 0xFF).astype(np.uint8).tobytes()


def volume_to_file(
    volume: BlockVolume,
    name: str = "Aeria module",
    author: str = "Aeria original generator",
    data_version: int = DEFAULT_DATA_VERSION,
    offset: Sequence[int] = (0, 0, 0),
) -> nbtlib.File:
    """Convert a :class:`BlockVolume` to a gzip-ready NBT ``File`` object."""
    if data_version != DEFAULT_DATA_VERSION:
        raise ValueError("this writer targets Java 1.21 / DataVersion 3953")
    if len(offset) != 3:
        raise ValueError("offset must contain three integers")
    width, height, length = volume.size
    if max(width, height, length) > 65535:
        raise ValueError("Sponge v2 dimensions are unsigned 16-bit values")
    palette = volume.palette
    palette_compound = Compound({value: Int(index) for index, value in enumerate(palette)})
    # NumPy's C-order iteration is exactly x fastest, then z, then y when the
    # array is transposed to (y, z, x) before flattening.
    indices = volume.data.transpose(1, 2, 0).reshape(-1)
    encoded = b"".join(encode_varint(int(index)) for index in indices)
    metadata = Compound(
        {
            "Name": String(name),
            "Author": String(author),
            # Zero makes builds reproducible; tools may replace it with a date.
            "Date": Long(0),
        }
    )
    fields = Compound(
        {
            "Version": Int(SCHEMATIC_VERSION),
            "DataVersion": Int(data_version),
            "Metadata": metadata,
            "Width": Short(width),
            "Height": Short(height),
            "Length": Short(length),
            "Offset": IntArray([int(v) for v in offset]),
            "PaletteMax": Int(len(palette)),
            "Palette": palette_compound,
            "BlockData": ByteArray(np.frombuffer(encoded, dtype=np.int8)),
            "BlockEntities": List[Compound](),
            "Entities": List[Compound](),
        }
    )
    return nbtlib.File(fields, root_name="Schematic", gzipped=True)


def save_schematic(
    volume: BlockVolume,
    path: str | Path,
    name: str | None = None,
    author: str = "Aeria original generator",
    data_version: int = DEFAULT_DATA_VERSION,
    offset: Sequence[int] = (0, 0, 0),
) -> Path:
    """Write one schematic, creating parent directories as needed."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    nbt = volume_to_file(volume, name or destination.stem, author, data_version, offset)
    nbt.save(destination, gzipped=True)
    return destination


def load_schematic(path: str | Path) -> BlockVolume:
    """Read a Sponge v2 schematic and reconstruct its block volume."""
    source = Path(path)
    nbt = nbtlib.load(source, gzipped=True)
    root = nbt["Schematic"] if "Schematic" in nbt and isinstance(nbt["Schematic"], Compound) else nbt
    if int(root.get("Version", 0)) != SCHEMATIC_VERSION:
        raise ValueError(f"unsupported schematic version in {source}")
    if int(root["DataVersion"]) != DEFAULT_DATA_VERSION:
        raise ValueError(f"expected DataVersion {DEFAULT_DATA_VERSION}, got {int(root['DataVersion'])}")
    width, height, length = (int(root[key]) & 0xFFFF for key in ("Width", "Height", "Length"))
    if min(width, height, length) <= 0:
        raise ValueError("schematic has an empty dimension")
    palette_tag = root["Palette"]
    palette = [None] * int(root.get("PaletteMax", len(palette_tag)))
    for key, index_tag in palette_tag.items():
        index = int(index_tag)
        if index < 0 or index >= len(palette):
            raise ValueError(f"palette index {index} outside PaletteMax")
        if palette[index] is not None:
            raise ValueError(f"duplicate palette index {index}")
        # Parsing here also rejects malformed block-state strings early.
        parse_block(key)
        palette[index] = key
    if any(value is None for value in palette):
        raise ValueError("palette contains gaps")
    indices = decode_varints(_bytes_tag(root["BlockData"]), width * height * length)
    volume = BlockVolume((width, height, length))
    # Decode in Y/Z/X order and assign directly through the public API.  This
    # is intentionally straightforward; modules are streamed one at a time.
    cursor = 0
    for y in range(height):
        for z in range(length):
            for x in range(width):
                index = indices[cursor]
                cursor += 1
                if index >= len(palette):
                    raise ValueError(f"BlockData references missing palette index {index}")
                value = palette[index]
                if value != AIR:
                    volume.set((x, y, z), value)
    offset = tuple(int(v) for v in root.get("Offset", IntArray([0, 0, 0])))
    volume.origin = offset
    return volume


# Friendly aliases for callers that use reader/writer terminology.
write_schematic = save_schematic
read_schematic = load_schematic
