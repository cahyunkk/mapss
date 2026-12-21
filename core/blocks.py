"""Minecraft Java 1.21 block-state parsing, formatting, and rotation.

A block state is stored canonically as ``minecraft:name[key=value,...]``.
Properties are sorted by key, as required by the Sponge schematic format.
The optional registry in ``data/blocks_1.21.json`` is used by the validator;
building itself remains usable without network access.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable, Mapping


DIRECTIONS = ("north", "east", "south", "west")
_BLOCK_RE = re.compile(r"^([a-z0-9_.-]+(?::[a-z0-9_.-]+)?)(?:\[(.*)\])?$")
_PROPERTY_RE = re.compile(r"^([a-z0-9_.-]+)=(true|false|-?[0-9]+|[a-z0-9_.-]+)$")

# A small fallback is useful for tests and for installations that only copy the
# Python package.  The full generated registry is preferred by validate_block.
CORE_BLOCKS = frozenset(
    {
        "air", "stone", "cobblestone", "cobblestone_wall", "mossy_cobblestone", "cracked_stone_bricks",
        "stone_bricks", "mossy_stone_bricks", "chiseled_stone_bricks", "deepslate",
        "deepslate_bricks", "granite", "diorite", "andesite", "dirt", "grass_block",
        "coarse_dirt", "podzol", "sand", "red_sand", "gravel", "clay", "water",
        "oak_log", "spruce_log", "birch_log", "dark_oak_log", "oak_planks",
        "spruce_planks", "birch_planks", "dark_oak_planks", "oak_slab",
        "spruce_slab", "birch_slab", "dark_oak_slab", "oak_stairs", "spruce_stairs",
        "birch_stairs", "dark_oak_stairs", "oak_fence", "spruce_fence", "birch_fence",
        "dark_oak_fence", "oak_door", "spruce_door", "birch_door", "dark_oak_door",
        "oak_trapdoor", "spruce_trapdoor", "birch_trapdoor", "dark_oak_trapdoor",
        "glass", "glass_pane", "iron_bars", "chain", "lantern", "soul_lantern",
        "torch", "soul_torch", "redstone_lamp", "white_banner", "black_banner",
        "red_banner", "blue_banner", "yellow_banner", "green_banner", "purple_banner",
        "flower_pot", "potted_fern", "potted_oak_sapling", "fern", "short_grass",
        "dead_bush", "wheat", "carrots", "potatoes", "beetroots", "melons", "pumpkin",
        "hay_block", "barrel", "chest", "crafting_table", "furnace", "bookshelf",
        "lectern", "bell", "clock", "item_frame", "painting", "ladder", "scaffolding",
        "cobweb", "moss_block", "moss_carpet", "vine", "lily_pad", "snow_block",
        "snow", "ice", "packed_ice", "blue_ice", "terracotta", "white_wool",
        "black_wool", "red_wool", "blue_wool", "yellow_wool", "green_wool",
        "purple_wool", "orange_wool", "light_gray_wool", "gray_wool", "brown_wool",
        "cyan_wool", "magenta_wool", "lime_wool", "pink_wool", "purple_stained_glass",
        "white_stained_glass", "black_stained_glass", "red_stained_glass",
        "blue_stained_glass", "yellow_stained_glass", "green_stained_glass",
        "light_gray_stained_glass", "orange_stained_glass", "gold_block", "iron_block",
        "diamond_block", "emerald_block", "copper_block", "waxed_copper_block",
        "cut_copper", "exposed_cut_copper", "oxidized_cut_copper", "gold_ore",
        "iron_ore", "coal_ore", "redstone_ore", "lapis_ore", "diamond_ore",
        "emerald_ore", "netherrack", "basalt", "blackstone", "crimson_stem",
        "warped_stem", "crimson_planks", "warped_planks", "crimson_stairs",
        "warped_stairs", "crimson_fence", "warped_fence", "crimson_door",
        "warped_door", "crimson_trapdoor", "warped_trapdoor", "end_stone",
        "purpur_block", "purpur_stairs", "purpur_slab", "obsidian", "crying_obsidian",
        "respawn_anchor", "beacon", "conduit", "sea_lantern", "prismarine",
        "prismarine_bricks", "dark_prismarine", "sponge", "wet_sponge", "kelp",
        "seagrass", "tube_coral", "brain_coral", "bubble_coral", "fire_coral",
        "horn_coral", "dead_tube_coral", "dead_brain_coral", "dead_bubble_coral",
        "dead_fire_coral", "dead_horn_coral", "coral_block", "coral_fan",
        "sunflower", "lilac", "rose_bush", "peony", "dandelion", "poppy",
        "blue_orchid", "allium", "azure_bluet", "red_tulip", "orange_tulip",
        "white_tulip", "pink_tulip", "oxeye_daisy", "cornflower", "lily_of_the_valley",
        "wither_rose", "torchflower", "pitcher_plant", "big_dripleaf", "small_dripleaf",
        "hanging_roots", "cave_vines", "cave_vines_plant", "spore_blossom",
        "glow_lichen", "amethyst_block", "budding_amethyst", "amethyst_cluster",
        "large_amethyst_bud", "medium_amethyst_bud", "small_amethyst_bud",
    }
)

# The last few entries are intentionally not emitted by the default generators;
# they are removed below if absent from the registry.  Keeping validation data
# separate makes it easy to replace with the exact server registry later.


def normalize_name(name: str) -> str:
    """Return a lower-case resource location with the minecraft namespace."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("block name must be a non-empty string")
    name = name.strip().lower()
    if ":" not in name:
        name = "minecraft:" + name
    if not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_.-]+", name):
        raise ValueError(f"invalid block resource location: {name!r}")
    return name


def _property_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    value = str(value).lower()
    if not _PROPERTY_RE.fullmatch(f"value={value}"):
        raise ValueError(f"invalid block property value: {value!r}")
    return value


def format_block(name: str, properties: Mapping[str, object] | None = None, **kwargs: object) -> str:
    """Format a block state with alphabetically sorted properties."""
    merged = dict(properties or {})
    merged.update(kwargs)
    clean = {str(k).lower(): _property_value(v) for k, v in merged.items()}
    name = normalize_name(name)
    if not clean:
        return name
    return f"{name}[" + ",".join(f"{k}={clean[k]}" for k in sorted(clean)) + "]"


def block(name: str, **properties: object) -> str:
    """Convenience constructor, e.g. ``block('oak_stairs', facing='north')``."""
    return format_block(name, properties)


def parse_block(value: str) -> tuple[str, dict[str, str]]:
    """Parse a canonical block state into ``(resource_location, properties)``."""
    if not isinstance(value, str) or not value:
        raise ValueError("block state must be a non-empty string")
    match = _BLOCK_RE.fullmatch(value.strip())
    if not match:
        raise ValueError(f"invalid block state: {value!r}")
    name = normalize_name(match.group(1))
    raw_properties = match.group(2)
    properties: dict[str, str] = {}
    if raw_properties:
        for item in raw_properties.split(","):
            prop = _PROPERTY_RE.fullmatch(item)
            if not prop:
                raise ValueError(f"invalid block property {item!r} in {value!r}")
            key, val = prop.groups()
            if key in properties:
                raise ValueError(f"duplicate block property {key!r}")
            properties[key] = val
    return name, dict(sorted(properties.items()))


def block_name(value: str) -> str:
    """Return only the resource location of a block state."""
    return parse_block(value)[0]


def rotate_block(value: str, turns: int = 1) -> str:
    """Rotate directional properties clockwise by ``turns`` quarter turns.

    ``facing``/``direction`` use north → east → south → west.  Log axes x/z
    are exchanged for odd turns.  Other properties are preserved.
    """
    turns %= 4
    name, properties = parse_block(value)
    if turns == 0:
        return format_block(name, properties)
    for key in ("facing", "direction"):
        if key in properties and properties[key] in DIRECTIONS:
            old = DIRECTIONS.index(properties[key])
            properties[key] = DIRECTIONS[(old + turns) % 4]
    if "axis" in properties and turns % 2:
        if properties["axis"] == "x":
            properties["axis"] = "z"
        elif properties["axis"] == "z":
            properties["axis"] = "x"
    if "rotation" in properties and properties["rotation"].isdigit():
        # 16 possible banner rotations; quarter turn = four steps.
        properties["rotation"] = str((int(properties["rotation"]) + turns * 4) % 16)
    return format_block(name, properties)


def face_block(value: str, facing: str) -> str:
    """Set the primary horizontal facing property to one of four directions."""
    if facing not in DIRECTIONS:
        raise ValueError(f"facing must be one of {DIRECTIONS}")
    name, properties = parse_block(value)
    if "facing" in properties or "direction" in properties:
        key = "facing" if "facing" in properties else "direction"
        properties[key] = facing
    elif name.split(":", 1)[-1].endswith(("_stairs", "_door", "_trapdoor")):
        # Directional properties may be omitted in a compact input state; add
        # the requested facing instead of silently leaving the default north.
        properties["facing"] = facing
    return format_block(name, properties)


def registry_path() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "blocks_1.21.json"


def load_registry() -> dict[str, list[dict[str, object]]]:
    """Load the vendored 1.21 block registry, or return an empty mapping."""
    path = registry_path()
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    # Accept either the compact mapping or the original minecraft-data list.
    if isinstance(raw, dict):
        return raw
    result: dict[str, list[dict[str, object]]] = {}
    for entry in raw:
        result[normalize_name(entry["name"])] = entry.get("states", [])
    return result


def validate_block(value: str, registry: Mapping[str, list[dict[str, object]]] | None = None) -> list[str]:
    """Return validation errors for a block state.

    When a registry is supplied, unknown block names and invalid property
    names/values are errors.  Properties may be omitted because Minecraft and
    WorldEdit fill omitted properties with their defaults.
    """
    errors: list[str] = []
    try:
        name, properties = parse_block(value)
    except ValueError as exc:
        return [str(exc)]
    if registry is None:
        registry = load_registry()
    short_name = name.split(":", 1)[1]
    if registry and name not in registry and short_name not in registry:
        errors.append(f"unknown Java 1.21 block: {name}")
        return errors
    if not registry:
        if name.startswith("minecraft:") and short_name not in CORE_BLOCKS:
            errors.append(f"block is not in the built-in Java 1.21 allowlist: {name}")
        return errors
    states = registry.get(name, registry.get(short_name, []))
    known = {str(item.get("name")): item for item in states}
    for key, val in properties.items():
        if key not in known:
            errors.append(f"unknown property {key} for {name}")
            continue
        definition = known[key]
        values = definition.get("values")
        if values is not None and val not in {str(v) for v in values}:
            errors.append(f"invalid value {key}={val} for {name}; expected {values}")
        elif definition.get("type") == "bool" and val not in {"true", "false"}:
            errors.append(f"invalid boolean {key}={val} for {name}")
    return errors


def validate_blocks(values: Iterable[str], registry: Mapping[str, list[dict[str, object]]] | None = None) -> dict[str, list[str]]:
    """Validate an iterable and return only entries that have errors."""
    loaded = load_registry() if registry is None else registry
    return {value: errors for value in values if (errors := validate_block(value, loaded))}
