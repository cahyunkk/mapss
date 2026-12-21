from __future__ import annotations

import io
import struct
import zlib
from pathlib import Path

import numpy as np
from nbtlib import Byte, Compound, File, Int, List, LongArray, String


def pack(values: object, bits: int) -> LongArray:
    values = [int(value) for value in values]
    per_long = 64 // bits if bits else 64
    longs: list[int] = []
    for base in range(0, len(values), per_long):
        word = 0
        for index, value in enumerate(values[base:base + per_long]):
            word |= value << (index * bits)
        if word & (1 << 63):
            word -= 1 << 64
        longs.append(word)
    return LongArray(longs)


def make_chunk() -> Compound:
    names = [
        Compound({"id": String("minecraft:air")}),
        Compound({"id": String("minecraft:stone")}),
        Compound({"id": String("minecraft:water")}),
        Compound({"id": String("minecraft:oak_log")}),
    ]
    indices = np.zeros(4096, dtype=np.uint32)
    indices[:256] = 1
    indices[1 + 1 * 16 + 1 * 256] = 2
    indices[2 + 2 * 16 + 2 * 256] = 3
    section = Compound({
        "Y": Byte(3),
        "block_states": Compound({"palette": List[Compound](names), "data": pack(indices, 4)}),
        "biomes": Compound({"palette": List[String]([String("minecraft:plains")])}),
    })
    raw_heights = np.full(256, 113, dtype=np.uint32)
    return Compound({
        "DataVersion": Int(3953), "xPos": Int(0), "zPos": Int(0), "yPos": Byte(-4),
        "status": String("minecraft:full"), "sections": List[Compound]([section]),
        "Heightmaps": Compound({"WORLD_SURFACE": pack(raw_heights, 9)}),
    })


def write_fixture_world(root: Path, chunks: list[Compound] | None = None) -> Path:
    world = root / "world"
    (world / "region").mkdir(parents=True)
    level = File({"Data": Compound({"DataVersion": Int(3953)})})
    level.save(world / "level.dat", gzipped=True)
    chunks = [make_chunk()] if chunks is None else chunks
    header = bytearray(8192)
    bodies: list[bytes] = []
    sector = 2
    for index, chunk in enumerate(chunks):
        buffer = io.BytesIO()
        File(chunk).write(buffer)
        payload = zlib.compress(buffer.getvalue())
        body = struct.pack(">I", len(payload) + 1) + bytes([2]) + payload
        body += bytes((-len(body)) % 4096)
        sectors = len(body) // 4096
        header[index * 4:index * 4 + 4] = sector.to_bytes(3, "big") + bytes([sectors])
        bodies.append(body)
        sector += sectors
    (world / "region" / "r.0.0.mca").write_bytes(header + b"".join(bodies))
    return world
