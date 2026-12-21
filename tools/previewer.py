"""Offline top-down/relief previews for terrain, roads, and block modules."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw

from analysis.roads import Road
from analysis.site_selection import Site
from core.blocks import parse_block
from core.builder import BlockVolume
from core.terrain_adapt import TerrainGrid
from tools.preview_text import draw_title, layout_title


def _short_name(value: str) -> str:
    return parse_block(value)[0].split(":", 1)[-1]


def block_color(value: str) -> tuple[int, int, int]:
    """Return a readable preview color, not an extracted game texture."""
    name = _short_name(value)
    if name in {"air", "cave_air", "void_air"}:
        return (18, 22, 28)
    if name in {"water", "bubble_column"}:
        return (40, 112, 190)
    if "leaves" in name or name in {"fern", "short_grass", "grass", "vine", "moss_block", "moss_carpet"}:
        return (50, 125, 60)
    if name in {"gold_block", "gold_ore", "lantern", "redstone_lamp", "soul_lantern"}:
        return (238, 190, 60)
    if "glass" in name or name in {"ice", "packed_ice", "blue_ice"}:
        return (155, 205, 225)
    if name in {"stone", "cobblestone", "stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks", "deepslate", "deepslate_bricks"}:
        return (125, 130, 137)
    if "planks" in name or "log" in name or "stairs" in name or "slab" in name or "fence" in name:
        return (143, 100, 60)
    if name in {"dirt", "grass_block", "farmland", "coarse_dirt", "podzol"}:
        return (112, 145, 70)
    if name in {"sand", "red_sand"}:
        return (218, 195, 135)
    wool_colors = {
        "white": (230, 230, 220), "black": (35, 35, 40), "red": (190, 60, 60),
        "blue": (60, 100, 190), "green": (60, 150, 80),
        "yellow": (230, 205, 70), "purple": (150, 90, 180), "gray": (125, 125, 125),
        "light_gray": (180, 180, 180), "orange": (220, 130, 50), "brown": (125, 85, 55),
        "cyan": (70, 180, 180), "magenta": (200, 70, 170), "lime": (140, 200, 60),
        "pink": (230, 140, 170),
    }
    for color_name, color in wool_colors.items():
        if name.startswith(color_name + "_") and ("wool" in name or "banner" in name or "stained_glass" in name):
            return color
    if "wool" in name or "banner" in name:
        return (180, 90, 150)
    if name in {"amethyst_block", "amethyst_cluster", "purple_stained_glass"}:
        return (177, 110, 210)
    if name in {"diamond_block", "emerald_block"}:
        return (70, 210, 180)
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    return (90 + digest[0] % 70, 90 + digest[1] % 70, 90 + digest[2] % 70)


def _shade(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(channel * factor))) for channel in color)  # type: ignore[return-value]


def _surface(volume: BlockVolume) -> tuple[np.ndarray, np.ndarray]:
    width, _, depth = volume.size
    heights = np.full((width, depth), -1, dtype=np.int32)
    surfaces = np.full((width, depth), "minecraft:air", dtype=object)
    for x in range(width):
        for z in range(depth):
            column = volume.data[x, :, z]
            occupied = np.flatnonzero(column)
            if len(occupied):
                y = int(occupied[-1])
                heights[x, z] = y
                surfaces[x, z] = volume.palette[int(column[y])]
    return heights, surfaces


def render_volume(volume: BlockVolume, path: str | Path, title: str | None = None, scale: int = 3) -> Path:
    """Render a top-down surface map with height-based relief shading."""
    if scale < 1:
        raise ValueError("scale must be positive")
    heights, surfaces = _surface(volume)
    width, _, depth = volume.size
    title_text = title or f"{volume.size[0]}x{volume.size[1]}x{volume.size[2]} | {volume.non_air_count()} blocks"
    content_width, content_height = depth * scale, width * scale
    canvas_width, canvas_height = max(content_width, 360), max(content_height, 120)
    title_layout = layout_title(title_text, canvas_width)
    image = Image.new("RGB", (canvas_width, canvas_height + title_layout.band_height), (20, 24, 30))
    draw = ImageDraw.Draw(image)
    offset_x = (canvas_width - content_width) // 2
    offset_y = title_layout.band_height + (canvas_height - content_height) // 2
    finite = heights[heights >= 0]
    low = int(finite.min()) if len(finite) else 0
    high = int(finite.max()) if len(finite) else 1
    for x in range(width):
        for z in range(depth):
            if heights[x, z] < 0:
                continue
            relief = (float(heights[x, z]) - low) / max(1, high - low)
            color = _shade(block_color(str(surfaces[x, z])), 0.68 + relief * 0.42)
            draw.rectangle(
                (
                    offset_x + z * scale, offset_y + x * scale,
                    offset_x + (z + 1) * scale - 1, offset_y + (x + 1) * scale - 1,
                ),
                fill=color,
            )
    draw_title(image, title_text, title_layout)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)
    return destination


def render_analysis(
    grid: TerrainGrid,
    path: str | Path,
    sites: Sequence[Site] = (),
    roads: Sequence[Road] = (),
    title: str = "Aeria terrain analysis",
    demo: bool = False,
    scale: int = 3,
) -> Path:
    """Render height, water, trees, site markers, and road polylines."""
    width, depth = grid.shape
    title_text = title + ("" if demo else f" | {width}x{depth} samples")
    content_width, content_height = depth * scale, width * scale
    canvas_width, canvas_height = max(content_width, 360), max(content_height, 120)
    title_layout = layout_title(title_text, canvas_width)
    banner_height = 24 if demo else 0
    title_height = title_layout.band_height + banner_height
    image = Image.new("RGB", (canvas_width, title_height + canvas_height), (20, 24, 30))
    draw = ImageDraw.Draw(image)
    offset_x = (canvas_width - content_width) // 2
    offset_y = title_height + (canvas_height - content_height) // 2
    finite = grid.heights[grid.seen & np.isfinite(grid.heights)]
    low = float(finite.min()) if len(finite) else 0.0
    high = float(finite.max()) if len(finite) else 1.0
    for x in range(width):
        for z in range(depth):
            if not grid.seen[x, z] or not np.isfinite(grid.heights[x, z]):
                color = (30, 34, 40)
            elif grid.water[x, z]:
                color = (40, 110, 185)
            else:
                t = (float(grid.heights[x, z]) - low) / max(1.0, high - low)
                color = (int(70 + t * 80), int(125 + t * 65), int(70 + t * 35))
                if np.isfinite(grid.trees[x, z]) and grid.trees[x, z] > 0.25:
                    color = _shade(color, 0.72)
            draw.rectangle(
                (offset_x + z * scale, offset_y + x * scale, offset_x + (z + 1) * scale - 1, offset_y + (x + 1) * scale - 1),
                fill=color,
            )
    for road in roads:
        if len(road.points) < 2:
            continue
        pixels = []
        for x, z in road.points:
            cell = grid.world_to_grid(x, z)
            if cell is not None:
                gx, gz = cell
                pixels.append((offset_x + gz * scale + scale // 2, offset_y + gx * scale + scale // 2))
        if len(pixels) > 1:
            draw.line(pixels, fill=(245, 205, 110), width=max(1, scale // 2))
    for site_index, site in enumerate(sites):
        cell = grid.world_to_grid(site.x, site.z)
        if cell is None:
            continue
        gx, gz = cell
        cx, cy = offset_x + gz * scale + scale // 2, offset_y + gx * scale + scale // 2
        radius = max(3, scale * 2)
        color = (255, 90, 90) if site.kind in {"capital", "castle"} else (245, 225, 150)
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=color, width=max(1, scale // 2))
        label = site.id if site.kind in {"capital", "castle"} else str(site_index + 1)
        draw.text((cx + radius + 1, cy - 4), label, fill=color)
    if demo:
        draw.rectangle((0, 0, image.width, banner_height), fill=(130, 30, 45))
        draw.text((8, 4), "DEMO ONLY - SYNTHETIC TERRAIN, NOT A MINECRAFT WORLD", fill=(255, 240, 220))
    draw_title(image, title_text, title_layout, offset_y=banner_height)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)
    return destination


def render_isometric(volume: BlockVolume, path: str | Path, title: str | None = None, scale: int = 3) -> Path:
    """Delegate to the exposed-voxel-face preview renderer."""
    from tools.voxel_preview import render_isometric as render
    return render(volume, path, title=title, scale=scale)


render_landmark = render_volume
