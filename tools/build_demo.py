"""Build a clearly labelled synthetic end-to-end demo (never a final world)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__ in {None, ""}:  # Allow direct script execution.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analysis.demo import make_demo_grid
from analysis.roads import route_network, save_roads
from analysis.site_selection import save_sites, select_sites
from analysis.analyze_world import save_grid
from tools.collision_check import check_sites
from tools.previewer import render_analysis


def build_demo(
    size: int = 512,
    output_dir: str | Path = "output/demo",
    sites_path: str | Path = "sites_demo.json",
    preview_dir: str | Path = "previews",
) -> dict[str, object]:
    grid, config = make_demo_grid(size=size, sample_step=4)
    selection = select_sites(grid, config, status="demo_only_not_a_world_selection")
    roads = route_network(grid, selection.sites, config)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    save_sites(selection, config, sites_path)
    save_roads(roads, output / "roads_demo.json")
    metrics = {"demo": True, "synthetic": True, "world": None, "chunks_read": 0}
    save_grid(grid, output / "terrain_demo.npz", metrics)
    preview_output = Path(preview_dir)
    render_analysis(grid, preview_output / "analysis_demo.png", title="Aeria | synthetic terrain demo", demo=True)
    render_analysis(grid, preview_output / "plan_demo.png", selection.sites, roads, title="Aeria | synthetic site/road demo", demo=True)
    collision = check_sites(selection.to_dict(config), [site.to_dict() for site in selection.sites], {
        "heights": grid.heights, "water": grid.water, "seen": grid.seen,
        "origin_x": int(grid.origin_x), "origin_z": int(grid.origin_z), "sample_step": int(grid.sample_step),
    })
    collision["demo"] = True
    (output / "collision_demo.json").write_text(json.dumps(collision, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"selection": selection.to_dict(config), "roads": len(roads), "collision": collision}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--output-dir", default="output/demo")
    parser.add_argument("--sites", default="sites_demo.json", help="site JSON destination")
    parser.add_argument("--previews", default="previews", help="preview image directory")
    args = parser.parse_args()
    result = build_demo(args.size, args.output_dir, args.sites, args.previews)
    print(f"demo sites: {len(result['selection']['sites'])}; roads: {result['roads']}")
    print("DEMO ONLY: synthetic terrain, not a Minecraft world or final kingdom layout")


if __name__ == "__main__":
    main()
