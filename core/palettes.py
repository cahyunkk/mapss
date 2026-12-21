"""Consistent, biome-aware material palettes for Aeria.

Palette entries are canonical block-state strings.  Variant selection is done
by seeded generators rather than by random global state.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .blocks import block


@dataclass(frozen=True)
class Palette:
    name: str
    wall: tuple[str, ...]
    trim: tuple[str, ...]
    roof: tuple[str, ...]
    wood: tuple[str, ...]
    floor: tuple[str, ...]
    accent: tuple[str, ...]


PALETTES: dict[str, Palette] = {
    "capital": Palette(
        "capital",
        (block("stone_bricks"), block("mossy_stone_bricks"), block("cracked_stone_bricks")),
        (block("chiseled_stone_bricks"), block("cobblestone")),
        (block("dark_oak_stairs"), block("red_stained_glass"), block("dark_oak_slab")),
        (block("dark_oak_planks"), block("oak_planks")),
        (block("stone_bricks"), block("cobblestone")),
        (block("gold_block"), block("blue_banner"), block("lantern")),
    ),
    "castle": Palette(
        "castle",
        (block("stone_bricks"), block("mossy_stone_bricks"), block("cracked_stone_bricks")),
        (block("cobblestone"), block("chiseled_stone_bricks")),
        (block("dark_oak_stairs"), block("dark_oak_slab")),
        (block("dark_oak_planks"), block("spruce_planks")),
        (block("stone_bricks"), block("cobblestone")),
        (block("red_banner"), block("iron_bars"), block("lantern")),
    ),
    "village": Palette(
        "village",
        (block("oak_planks"), block("spruce_planks"), block("birch_planks")),
        (block("oak_log"), block("spruce_log"), block("cobblestone")),
        (block("oak_stairs"), block("spruce_stairs"), block("dark_oak_stairs")),
        (block("oak_planks"), block("birch_planks")),
        (block("oak_planks"), block("gravel"), block("dirt")),
        (block("white_banner"), block("flower_pot"), block("lantern")),
    ),
    "forest": Palette(
        "forest",
        (block("spruce_planks"), block("oak_planks")),
        (block("spruce_log"), block("mossy_cobblestone")),
        (block("spruce_stairs"), block("dark_oak_stairs")),
        (block("spruce_planks"), block("oak_planks")),
        (block("dirt"), block("gravel")),
        (block("moss_block"), block("fern"), block("lantern")),
    ),
    "snow": Palette(
        "snow",
        (block("spruce_planks"), block("stone_bricks")),
        (block("spruce_log"), block("cobblestone")),
        (block("spruce_stairs"), block("snow_block")),
        (block("spruce_planks"), block("birch_planks")),
        (block("snow_block"), block("dirt")),
        (block("lantern"), block("red_banner")),
    ),
    "desert": Palette(
        "desert",
        (block("sand"), block("red_sand"), block("terracotta")),
        (block("cobblestone"), block("sand")),
        (block("dark_oak_stairs"), block("terracotta")),
        (block("oak_planks"), block("dark_oak_planks")),
        (block("sand"), block("red_sand")),
        (block("yellow_banner"), block("lantern")),
    ),
    "ruins": Palette(
        "ruins",
        (block("cracked_stone_bricks"), block("mossy_stone_bricks"), block("cobblestone")),
        (block("mossy_cobblestone"), block("stone_bricks")),
        (block("dark_oak_stairs"), block("moss_block")),
        (block("dark_oak_planks"), block("spruce_planks")),
        (block("cobblestone"), block("gravel")),
        (block("moss_block"), block("vine"), block("soul_lantern")),
    ),
}


def palette_for(zone: str, biome: str = "plains") -> Palette:
    """Select a zone palette and adapt it to the local biome."""
    key = zone.lower()
    if key not in PALETTES:
        key = "village"
    biome = biome.lower()
    if "snow" in biome or "ice" in biome or "frozen" in biome:
        key = "snow" if key in {"village", "forest"} else key
    elif "desert" in biome or "savanna" in biome or "badlands" in biome:
        key = "desert" if key in {"village", "forest"} else key
    elif "forest" in biome or "taiga" in biome or "jungle" in biome:
        key = "forest" if key == "village" else key
    elif "ruin" in key:
        key = "ruins"
    return PALETTES[key]


def choose_variant(rng, choices: Iterable[str]) -> str:
    """Choose one material from a non-empty palette sequence."""
    items = tuple(choices)
    if not items:
        raise ValueError("palette cannot be empty")
    return items[int(rng.integers(len(items)))]


def mixed_stone(rng, palette: Palette) -> str:
    """Return mostly structural stone with occasional age/moss variation."""
    value = float(rng.random())
    if value < 0.72:
        return palette.wall[0]
    if value < 0.88 and len(palette.wall) > 1:
        return palette.wall[1]
    return palette.wall[-1]
