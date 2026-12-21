"""Validate Aeria schematics and, when supplied, a Java 1.21 world."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Iterator

import nbtlib
from nbtlib import Compound

if __package__ in {None, ""}:  # Allow direct script execution.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.blocks import load_registry, validate_block
from core.schematic import DEFAULT_DATA_VERSION, decode_varints
from core.world_io import (
    AnvilError, RegionFile, _palette_name, analyze_chunk, chunk_status,
    is_full_chunk, read_level_dat, world_border_state,
)


def _root(nbt: Compound) -> Compound:
    if "Schematic" in nbt and isinstance(nbt["Schematic"], Compound):
        return nbt["Schematic"]
    return nbt


def _bytes(tag: object) -> bytes:
    import numpy as np
    return (np.asarray(tag, dtype=np.int64) & 0xFF).astype(np.uint8).tobytes()


def validate_schematic(path: str | Path) -> dict[str, object]:
    """Validate NBT structure, DataVersion, palette, and BlockData length."""
    source = Path(path)
    errors: list[str] = []
    warnings: list[str] = []
    registry = load_registry()
    try:
        nbt = nbtlib.load(source, gzipped=True)
        root = _root(nbt)
        if int(root.get("Version", 0)) != 2:
            errors.append("schematic is not Sponge v2")
        if int(root.get("DataVersion", 0)) != DEFAULT_DATA_VERSION:
            errors.append(f"DataVersion must be {DEFAULT_DATA_VERSION}")
        width, height, length = (int(root[key]) & 0xFFFF for key in ("Width", "Height", "Length"))
        if min(width, height, length) <= 0:
            errors.append("empty schematic dimension")
        palette = root["Palette"]
        palette_max = int(root.get("PaletteMax", len(palette)))
        if palette_max != len(palette):
            warnings.append("PaletteMax differs from the number of palette entries")
        for key in palette:
            errors.extend(f"{key}: {error}" for error in validate_block(key, registry))
        indices = decode_varints(_bytes(root["BlockData"]), width * height * length)
        for index in indices:
            if index < 0 or index >= palette_max:
                errors.append(f"BlockData references invalid palette index {index}")
                break
    except Exception as exc:
        errors.append(f"cannot read schematic: {exc}")
    return {"file": str(source), "passed": not errors, "errors": errors, "warnings": warnings}


def _chunk_block_names(chunk: Compound) -> Iterator[str]:
    for section in chunk.get("sections", []):
        container = section.get("block_states")
        if not isinstance(container, Compound):
            continue
        for entry in container.get("palette", []):
            try:
                yield _palette_name(entry)
            except Exception as exc:
                yield f"INVALID_PALETTE_ENTRY:{exc}"


def validate_world(world_path: str | Path, detailed: bool = True) -> dict[str, object]:
    """Perform read-only world, chunk, block, level.dat, and border checks.

    ``detailed=False`` skips packed block/biome array decoding for large worlds.
    Chunk status, DataVersion, and palette block names are still validated.
    """
    world = Path(world_path)
    errors: list[str] = []
    warnings: list[str] = []
    chunks = 0
    regions = 0
    invalid_blocks: dict[str, int] = {}
    level_read = False
    border_state: dict[str, object] = {"status": "unverified", "custom": False, "tags": [], "non_default": [], "present": []}
    status_counts: Counter[str] = Counter()
    full_chunks = 0
    partial_chunks = 0
    registry = load_registry()
    try:
        level = read_level_dat(world)
        level_read = True
        version = int(level.get("DataVersion", 0))
        if version != DEFAULT_DATA_VERSION:
            errors.append(f"level.dat DataVersion {version}, expected {DEFAULT_DATA_VERSION}")
        border_state = world_border_state(level)
        if border_state["custom"]:
            errors.append(f"custom WorldBorder settings found: {border_state}")
    except Exception as exc:
        errors.append(f"level.dat check failed: {exc}")
    region_dir = world / "region"
    region_files = sorted(region_dir.glob("r.*.*.mca")) if region_dir.is_dir() else []
    if not region_files:
        errors.append("no region files found")
    for path in region_files:
        regions += 1
        try:
            region = RegionFile(path)
            for chunk_x, chunk_z, chunk in region.iter_chunks():
                chunks += 1
                status = chunk_status(chunk) or "unknown"
                status_counts[status] += 1
                if is_full_chunk(chunk):
                    full_chunks += 1
                else:
                    partial_chunks += 1
                version = int(chunk.get("DataVersion", 0))
                if version != DEFAULT_DATA_VERSION:
                    errors.append(f"chunk {chunk_x},{chunk_z} has DataVersion {version}")
                if detailed and is_full_chunk(chunk):
                    try:
                        # Decode actual packed arrays only for completed chunks;
                        # partial chunks have placeholder/empty sections.
                        analyze_chunk(chunk, detailed=True)
                    except Exception as exc:
                        errors.append(f"chunk {chunk_x},{chunk_z} has invalid block/biome data: {exc}")
                for name in set(_chunk_block_names(chunk)):
                    block_errors = validate_block(name, registry)
                    if block_errors:
                        invalid_blocks[name] = invalid_blocks.get(name, 0) + 1
                        errors.append(f"chunk {chunk_x},{chunk_z}: {name}: {'; '.join(block_errors)}")
        except Exception as exc:
            errors.append(f"region {path.name} failed: {exc}")
    if chunks and full_chunks == 0:
        errors.append("no completed (full) chunks found for terrain validation")
    if partial_chunks:
        warnings.append(f"{partial_chunks} partial chunks skipped for terrain analysis")
    if invalid_blocks:
        warnings.append(f"invalid block states found in {len(invalid_blocks)} palette entries")
    return {
        "world": str(world),
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "regions_read": regions,
        "chunks_read": chunks,
        "detailed_block_decoding": detailed,
        "full_chunks": full_chunks,
        "partial_chunks": partial_chunks,
        "chunk_statuses": dict(sorted(status_counts.items())),
        "invalid_blocks": invalid_blocks,
        "world_border": border_state["status"] if level_read else "unverified",
        "world_border_custom": bool(border_state["custom"]) if level_read else None,
        "world_border_details": border_state,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", help="world folder to validate")
    parser.add_argument("--schem-dir", help="directory containing .schem files")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--fast", action="store_true", help="skip full chunk block/biome array decoding on large worlds")
    args = parser.parse_args()
    if not args.world and not args.schem_dir:
        parser.error("supply --world and/or --schem-dir")
    report: dict[str, object] = {}
    failed = False
    if args.schem_dir:
        files = sorted(Path(args.schem_dir).glob("*.schem"))
        if not files:
            report["schematics"] = {"passed": False, "errors": ["no .schem files found"]}
            failed = True
        else:
            results = [validate_schematic(path) for path in files]
            schematic_passed = all(result["passed"] for result in results)
            report["schematics"] = {
                "passed": schematic_passed,
                "warnings_only_passed": schematic_passed and any(result["warnings"] for result in results),
                "files_checked": len(results),
                "results": results,
            }
            failed = failed or not schematic_passed
    if args.world:
        report["world"] = validate_world(args.world, detailed=not args.fast)
        failed = failed or not report["world"]["passed"]
    report["passed"] = not failed
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
