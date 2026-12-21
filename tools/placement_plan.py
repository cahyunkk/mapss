"""Create a geometry placement template for a future FAWE paste session.

No command is run by this tool.  The text template is deliberately commented:
coordinates are not ready-to-paste instructions until terrain, collision,
clipboard rotation/pivot, and foundation checks pass on a copied world.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__ in {None, ""}:  # Allow direct script execution.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.footprint import (
    footprint_bounds, normalize_rotation, rotated_size, site_footprint_dimensions,
)
from core.module_catalog import module_for_site


def make_plan(sites_path: str | Path, manifest_path: str | Path) -> dict[str, object]:
    sites_data = json.loads(Path(sites_path).read_text(encoding="utf-8"))
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    module_entries = {entry["id"]: entry for entry in manifest.get("modules", [])}
    placements: list[dict[str, object]] = []
    warnings: list[str] = []
    kind_indices: dict[str, int] = {}
    for site in sites_data.get("sites", []):
        kind = str(site.get("kind", "unknown"))
        site_id = str(site.get("id", "unknown"))
        site_index = kind_indices.get(kind, 0)
        kind_indices[kind] = site_index + 1
        module = site.get("module")
        if module is None:
            try:
                module = module_for_site(kind, site_index)
            except ValueError:
                warnings.append(f"{site_id}: {kind} needs a custom/smaller-town layout; no automatic placement")
                continue
        if not isinstance(module, str) or module not in module_entries:
            warnings.append(f"{site_id}: module {module} is missing from manifest")
            continue
        entry = module_entries[module]
        size = entry.get("size_xyz")
        if not isinstance(size, list) or len(size) != 3:
            warnings.append(f"{site_id}: module {module} has no valid size_xyz in manifest")
            continue
        try:
            width, _height, depth = (int(value) for value in size)
            declared = site_footprint_dimensions(site)
            if declared is not None and declared != (width, depth):
                warnings.append(
                    f"{site_id}: site footprint {declared} does not match module {module} footprint {(width, depth)}"
                )
                continue
            rotation = normalize_rotation(site.get("rotation", 0))
            rotated_width, rotated_depth = rotated_size(width, depth, rotation)
            bounds = footprint_bounds(int(site["x"]), int(site["z"]), width, depth, rotation)
            paste_y = int(site["y"]) - 2
        except (KeyError, TypeError, ValueError) as exc:
            warnings.append(f"{site_id}: invalid placement geometry: {exc}")
            continue
        placements.append({
            "site_id": site.get("id"),
            "module": module,
            # paste_xyz is the lower X/Z origin after rotation, not the site
            # center.  The y foundation offset remains a template assumption.
            "paste_xyz": [bounds[0], paste_y, bounds[1]],
            "rotation_degrees": rotation,
            "rotation_pivot_xyz": [int(site["x"]), int(site["y"]), int(site["z"])],
            "footprint": {
                "width": width, "depth": depth,
                "rotated_width": rotated_width, "rotated_depth": rotated_depth,
                "bounds_xz": list(bounds),
            },
            "foundation_offset_y": -2,
            "status": "template_not_executed",
            "requires": [
                "terrain adaptation", "collision check", "rotation handling",
                "verify FAWE clipboard pivot and rotated bounds", "FAWE test on a copy",
            ],
        })
    status = sites_data.get("status", "unknown")
    return {
        "kingdom": "Aeria",
        "status": status if placements else "pending_world_analysis",
        "placements": placements,
        "warnings": warnings,
        "world_border": "not_created_by_this_tool",
        "anchor_convention": "paste_xyz is the lower X/Z origin after rotation; site x/z is a reference block, not an assumed clipboard center",
        "note": "This is a placement template, not a completed world or an executed FAWE script. Verify rotation pivot and bounds with a no-paste preview on a copy.",
    }


def write_templates(plan: dict[str, object], output_dir: str | Path) -> tuple[Path, Path]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    plan_path = output / "placement_plan.json"
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Aeria FAWE GEOMETRY TEMPLATE — NOT A READY-TO-RUN SCRIPT",
        "# Use only on a disposable copy after all checks pass. Every command below is commented.",
        "# paste_xyz is the planned lower X/Z origin after rotation; it is not an assumed clipboard center.",
        "# Verify the clipboard origin/pivot and expected bounds with //paste -n -a before any real paste.",
        "# Rotation and foundation adaptation must be handled before pasting; teleporting alone does not set a pivot.",
        "",
    ]
    for placement in plan.get("placements", []):
        module = str(placement["module"])
        x, y, z = placement["paste_xyz"]
        pivot = placement["rotation_pivot_xyz"]
        bounds = placement["footprint"]["bounds_xz"]
        lines.extend([
            f"# {placement['site_id']} -> {module}; rotation {placement['rotation_degrees']} degrees",
            f"# planned paste origin: {x} {y} {z}; expected X/Z bounds: {bounds}",
            f"# reference pivot: {pivot[0]} {pivot[1]} {pivot[2]}; reference teleport: /tp {pivot[0]} {pivot[1] + 1} {pivot[2]}",
            "# Load the module, apply the recorded rotation with FAWE, and verify its clipboard pivot on a copy.",
            "# Preview with //paste -n -a; only after reviewing bounds/foundation run //paste -a.",
            "",
        ])
    if not plan.get("placements"):
        lines.append("# No placements: sites.json is pending or has no verified sites.")
    commands_path = output / "fawe_commands.txt"
    commands_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return plan_path, commands_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sites", default="sites.json")
    parser.add_argument("--manifest", default="output/schem/manifest.json")
    parser.add_argument("--output-dir", default="output/fawe")
    args = parser.parse_args()
    plan = make_plan(args.sites, args.manifest)
    plan_path, commands_path = write_templates(plan, args.output_dir)
    print(f"wrote {plan_path} and {commands_path}; no FAWE command was executed")


if __name__ == "__main__":
    main()
