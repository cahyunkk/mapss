"""Stream a Java 1.21 world into a sampled terrain grid and plan Aeria."""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

if __package__ in {None, ""}:  # Allow `python analysis/analyze_world.py`.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analysis.roads import route_network, save_roads
from analysis.site_selection import save_sites, select_sites
from core.config import KingdomConfig
from core.terrain_adapt import TerrainGrid
from core.world_io import (
    AnvilError, RegionFile, WorldReader, analyze_chunk, chunk_status,
    is_full_chunk, read_level_dat,
)
from tools.previewer import render_analysis


def analyze_world(
    world_path: str | Path,
    config: KingdomConfig,
    sample_step: int = 4,
    detailed: bool = True,
    strict: bool = False,
) -> tuple[TerrainGrid, dict[str, object]]:
    """Read only chunks intersecting the kingdom build area.

    The returned grid uses world-block sample points spaced ``sample_step``
    apart.  Unseen cells remain marked as unseen and are never treated as flat
    ground by site selection.
    """
    if sample_step <= 0:
        raise ValueError("sample_step must be positive")
    level = read_level_dat(world_path)
    level_version = int(level.get("DataVersion", 0))
    if level_version != config.data_version:
        raise ValueError(f"level.dat DataVersion {level_version} does not match target {config.data_version}")
    reader = WorldReader(world_path)
    region_files = reader.region_files()
    if not region_files:
        raise AnvilError(f"no region files found in {reader.region_path}")
    min_cx = math.floor(config.build_min_x / 16)
    max_cx = math.floor((config.build_max_x - 1) / 16)
    min_cz = math.floor(config.build_min_z / 16)
    max_cz = math.floor((config.build_max_z - 1) / 16)
    bounds = (min_cx, min_cz, max_cx, max_cz)
    width = math.ceil((config.build_max_x - config.build_min_x) / sample_step)
    depth = math.ceil((config.build_max_z - config.build_min_z) / sample_step)
    heights = np.full((width, depth), np.nan, dtype=np.float32)
    water = np.zeros((width, depth), dtype=bool)
    biomes = np.full((width, depth), "", dtype=object)
    trees = np.full((width, depth), np.nan, dtype=np.float32)
    seen = np.zeros((width, depth), dtype=bool)
    errors: list[str] = []
    chunk_count = 0
    chunk_entries = 0
    partial_chunks = 0
    status_counts: Counter[str] = Counter()
    for path in region_files:
        region = RegionFile(path)
        for chunk_x, chunk_z, root in region.iter_chunks(bounds=bounds):
            chunk_entries += 1
            status_counts[chunk_status(root) or "unknown"] += 1
            # A region location can point to a partially generated chunk.
            # Its empty/placeholder sections are not terrain and must remain
            # unseen instead of becoming a fake flat build site.
            if not is_full_chunk(root):
                partial_chunks += 1
                continue
            try:
                analysis = analyze_chunk(root, detailed=detailed)
            except AnvilError as exc:
                message = f"{path.name} chunk {chunk_x},{chunk_z}: {exc}"
                errors.append(message)
                if strict:
                    raise
                continue
            chunk_count += 1
            for local_x in range(16):
                world_x = chunk_x * 16 + local_x
                grid_x = (world_x - config.build_min_x) // sample_step
                if not (0 <= grid_x < width) or (world_x - config.build_min_x) % sample_step:
                    continue
                for local_z in range(16):
                    world_z = chunk_z * 16 + local_z
                    grid_z = (world_z - config.build_min_z) // sample_step
                    if not (0 <= grid_z < depth) or (world_z - config.build_min_z) % sample_step:
                        continue
                    heights[grid_x, grid_z] = analysis.heights[local_x, local_z]
                    water[grid_x, grid_z] = analysis.water[local_x, local_z]
                    biomes[grid_x, grid_z] = analysis.biomes[local_x, local_z]
                    trees[grid_x, grid_z] = analysis.tree_density[local_x, local_z]
                    seen[grid_x, grid_z] = True
    if chunk_count == 0:
        raise AnvilError("no readable full chunks intersect the requested kingdom area")
    grid = TerrainGrid(heights, water, biomes, trees, config.build_min_x, config.build_min_z, sample_step, seen)
    metrics: dict[str, object] = {
        "world": str(world_path),
        "level_data_version": level_version,
        "regions_read": len(region_files),
        "chunks_read": chunk_count,
        "chunk_entries_read": chunk_entries,
        "partial_chunks_skipped": partial_chunks,
        "chunk_statuses": dict(sorted(status_counts.items())),
        "chunk_bounds": list(bounds),
        "sample_step": sample_step,
        "detailed_blocks": detailed,
        "water_analysis_complete": detailed,
        "water_fraction": float(
            np.count_nonzero(grid.water & grid.seen) / max(1, np.count_nonzero(grid.seen))
        ),
        "unseen_fraction": float(1.0 - np.count_nonzero(seen) / seen.size),
        "errors": errors,
    }
    return grid, metrics


def coarsen_grid(grid: TerrainGrid, target_step: int = 4) -> TerrainGrid:
    """Return a regular subsample for scoring while retaining the original grid for audit."""
    if target_step <= 0 or target_step < grid.sample_step or target_step % grid.sample_step:
        raise ValueError("target_step must be a positive multiple of grid.sample_step")
    stride = target_step // grid.sample_step
    if stride == 1:
        return grid
    xs = slice(None, None, stride)
    zs = slice(None, None, stride)
    return TerrainGrid(
        grid.heights[xs, zs].copy(), grid.water[xs, zs].copy(),
        grid.biomes[xs, zs].copy(), grid.trees[xs, zs].copy(),
        origin_x=grid.origin_x, origin_z=grid.origin_z, sample_step=target_step,
        seen=grid.seen[xs, zs].copy(),
    )


def save_grid(grid: TerrainGrid, path: str | Path, metrics: dict[str, object]) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        destination,
        heights=grid.heights,
        water=grid.water,
        biomes=grid.biomes,
        trees=grid.trees,
        seen=grid.seen,
        origin_x=np.asarray(grid.origin_x),
        origin_z=np.asarray(grid.origin_z),
        sample_step=np.asarray(grid.sample_step),
        metrics=json.dumps(metrics, ensure_ascii=False),
    )
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", required=True, help="path to a Java 1.21 world folder")
    parser.add_argument("--seed", type=int, default=184729)
    parser.add_argument("--kingdom-size", type=int, default=1024)
    parser.add_argument("--margin", type=int, default=256)
    parser.add_argument("--origin-x", type=int, default=0)
    parser.add_argument("--origin-z", type=int, default=0)
    parser.add_argument("--step", type=int, default=4, help="horizontal sample spacing in blocks")
    parser.add_argument("--fast", action="store_true", help="use heightmaps only; water/tree analysis is incomplete")
    parser.add_argument("--strict", action="store_true", help="stop on the first unreadable/unsupported chunk")
    parser.add_argument("--output-dir", default="output/analysis")
    parser.add_argument("--sites", default="sites.json", help="site JSON destination")
    parser.add_argument("--preview-dir", default="previews", help="analysis/plan PNG destination")
    parser.add_argument("--no-sites", action="store_true")
    args = parser.parse_args()
    config = KingdomConfig(args.seed, args.kingdom_size, args.margin, args.origin_x, args.origin_z)
    grid, metrics = analyze_world(args.world, config, sample_step=args.step, detailed=not args.fast, strict=args.strict)
    output = Path(args.output_dir)
    save_grid(grid, output / "terrain.npz", metrics)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    preview_output = Path(args.preview_dir)
    preview_output.mkdir(parents=True, exist_ok=True)
    render_analysis(grid, preview_output / "analysis.png", title="Aeria | world terrain analysis")
    if not args.no_sites:
        # Full-resolution grids are for footprint audit.  Scoring and A* use a
        # regular 4-block view so a step-1 world does not require millions of
        # expensive feature patches or A* nodes.
        selection_grid = coarsen_grid(grid, 4) if grid.sample_step < 4 else grid
        audit_grid = grid if selection_grid is not grid else None
        selection = select_sites(selection_grid, config, audit_grid=audit_grid)
        selection.metrics["analysis_sample_step"] = float(grid.sample_step)
        selection.metrics["selection_sample_step"] = float(selection_grid.sample_step)
        save_sites(selection, config, args.sites)
        roads = route_network(selection_grid, selection.sites, config)
        save_roads(roads, output / "roads.json")
        render_analysis(selection_grid, preview_output / "plan.png", selection.sites, roads, title="Aeria | proposed sites and roads")
        print(f"selected {len(selection.sites)} sites; warnings: {selection.warnings}")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print("Analysis complete; collision, border, and in-game checks are still required.")


if __name__ == "__main__":
    main()
