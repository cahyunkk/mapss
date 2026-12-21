"""Build, validate, round-trip, and preview original Aeria schematics."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Sequence

if __package__ in {None, ""}:  # Allow `python tools/build_schematics.py`.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.blocks import validate_blocks
from core.builder import BlockVolume
from core.module_catalog import ModuleSpec, module_specs
from core.schematic import DEFAULT_DATA_VERSION, load_schematic, save_schematic
from tools.previewer import render_isometric, render_volume


def _specs() -> list[ModuleSpec]:
    """Backward-compatible name for the shared module catalog."""
    return module_specs()


def _same_blocks(first: BlockVolume, second: BlockVolume) -> bool:
    if first.size != second.size or first.non_air_count() != second.non_air_count():
        return False
    return all(a == b for a, b in zip(first.iter_blocks(), second.iter_blocks()))


def build_modules(
    output_dir: str | Path = "output/schem",
    preview_dir: str | Path = "previews/landmarks",
    only: Sequence[str] | None = None,
    roundtrip: bool = True,
    previews: bool = True,
) -> dict[str, object]:
    """Build selected modules and return their manifest dictionary."""
    output = Path(output_dir)
    preview_output = Path(preview_dir)
    output.mkdir(parents=True, exist_ok=True)
    specs = _specs()
    if only:
        wanted = set(only)
        specs = [spec for spec in specs if spec.id in wanted]
        missing = wanted - {spec.id for spec in specs}
        if missing:
            raise ValueError(f"unknown module ids: {sorted(missing)}")
    entries: list[dict[str, object]] = []
    for spec in specs:
        volume = spec.factory()
        errors = validate_blocks(volume.palette)
        if errors:
            raise ValueError(f"{spec.id} has invalid Java 1.21 blocks: {errors}")
        schematic_path = output / f"{spec.id}.schem"
        save_schematic(volume, schematic_path, name=f"Aeria - {spec.id}", data_version=DEFAULT_DATA_VERSION)
        if roundtrip:
            restored = load_schematic(schematic_path)
            if not _same_blocks(volume, restored):
                raise ValueError(f"schematic round-trip mismatch for {spec.id}")
        if previews:
            scale = max(1, min(8, 500 // max(volume.size[0], volume.size[2])))
            render_volume(volume, preview_output / f"{spec.id}.png", title=f"Aeria | {spec.id} | {volume.non_air_count()} blocks", scale=scale)
            iso_scale = max(1, min(6, 700 // max(volume.size[0] + volume.size[2], 1)))
            render_isometric(volume, preview_output / f"{spec.id}_iso.png", title=f"Aeria | {spec.id} | isometric preview", scale=iso_scale)
        entries.append({
            "id": spec.id,
            "description": spec.description,
            "file": schematic_path.name,
            "size_xyz": list(volume.size),
            "non_air_blocks": volume.non_air_count(),
            "palette_entries": len(volume.palette),
            "data_version": DEFAULT_DATA_VERSION,
            "sha256": hashlib.sha256(schematic_path.read_bytes()).hexdigest(),
            "status": "offline_module_not_pasted",
            "foundation_note": "Local y=0 is the lowest foundation layer; adapt/paste at a validated site with a foundation offset.",
        })
        print(f"built {spec.id}: {volume.size}, {volume.non_air_count()} blocks")
    manifest: dict[str, object] = {
        "kingdom": "Aeria",
        "minecraft_version": "1.21",
        "data_version": DEFAULT_DATA_VERSION,
        "format": "Sponge Schematic v2",
        "world_status": "not_pasted",
        "modules": entries,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "README.md").write_text(
        "# Aeria offline schematic modules\n\n"
        "These are original vanilla-block modules for Minecraft Java 1.21 / DataVersion 3953.\n"
        "They have **not** been pasted into a world. Load them with FAWE/WorldEdit only after\n"
        "selecting and adapting a real terrain site. See ../../README.md for the safe workflow.\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="output/schem")
    parser.add_argument("--previews", default="previews/landmarks")
    parser.add_argument("--only", help="comma-separated module ids")
    parser.add_argument("--no-roundtrip", action="store_true")
    parser.add_argument("--no-previews", action="store_true")
    args = parser.parse_args()
    only = args.only.split(",") if args.only else None
    manifest = build_modules(args.output, args.previews, only=only, roundtrip=not args.no_roundtrip, previews=not args.no_previews)
    print(f"manifest: {len(manifest['modules'])} modules; world status: {manifest['world_status']}")


if __name__ == "__main__":
    main()
