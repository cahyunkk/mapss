"""Single source of truth for exported module factories and site variants.

Keeping the factories here lets terrain analysis and placement planning inspect
exactly the same dimensions as schematic export, without importing preview or
FAWE tooling.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from .builder import BlockVolume
from generators.decor import cart, dock, lantern_post, statue, well
from generators.fields import make_field, make_orchard
from generators.houses import make_house
from generators.towers import make_watchtower, make_windmill
from generators.villages import make_village
from landmarks.capital import make_capital
from landmarks.castle import make_castle
from landmarks.cathedral import make_cathedral
from landmarks.city_gate import make_city_gate
from landmarks.fort import make_fort
from landmarks.small_town import make_small_town
from landmarks.clock_tower import make_clock_tower
from landmarks.crystal_tower import make_crystal_tower
from landmarks.giant_tree import make_giant_tree
from landmarks.ruins import make_ruins
from landmarks.stone_bridge import make_stone_bridge


@dataclass(frozen=True)
class ModuleSpec:
    id: str
    description: str
    factory: Callable[[], BlockVolume]


def module_specs() -> list[ModuleSpec]:
    return [
        ModuleSpec("capital", "Walled capital with four gates and districts", lambda: make_capital()),
        ModuleSpec("castle_vaeloria", "Layered hill castle and throne room", lambda: make_castle()),
        ModuleSpec("cathedral_aeria", "Gothic cathedral, bell tower, and plaza", lambda: make_cathedral()),
        ModuleSpec("city_gate", "Twin-towered fortified gate", lambda: make_city_gate()),
        ModuleSpec("small_town", "Compact walled town with two gates and market districts", lambda: make_small_town()),
        ModuleSpec("fort", "Compact hill fort with a lit central keep", lambda: make_fort()),
        ModuleSpec("clock_tower", "Four-faced clock tower and bell spire", lambda: make_clock_tower()),
        ModuleSpec("windmill", "Large windmill with four sails", lambda: make_windmill()),
        ModuleSpec("windmill_large", "Larger windmill variant", lambda: make_windmill(scale=2)),
        ModuleSpec("watchtower", "Stone watchtower with lookout", lambda: make_watchtower()),
        ModuleSpec("village_farm", "Farm village character", lambda: make_village(character="farm")),
        ModuleSpec("village_fisher", "Fisher village and pier character", lambda: make_village(character="fisher")),
        ModuleSpec("village_vineyard", "Vineyard village character", lambda: make_village(character="vineyard")),
        ModuleSpec("village_miner", "Miner village and mine entrance", lambda: make_village(character="miner")),
        ModuleSpec("village_rancher", "Rancher village character", lambda: make_village(character="rancher")),
        ModuleSpec("village_forest", "Forest village character", lambda: make_village(character="forest")),
        ModuleSpec("ruins", "Ancient ruins and dungeon stair", lambda: make_ruins()),
        ModuleSpec("crystal_tower", "Original amethyst crystal spire", lambda: make_crystal_tower()),
        ModuleSpec("giant_tree", "Original giant landmark tree", lambda: make_giant_tree()),
        ModuleSpec("stone_bridge", "Arched stone bridge", lambda: make_stone_bridge()),
        ModuleSpec("house_cottage", "Cottage generator variant", lambda: make_house(style="cottage")),
        ModuleSpec("house_townhouse", "Townhouse generator variant", lambda: make_house(style="townhouse")),
        ModuleSpec("house_longhouse", "Longhouse generator variant", lambda: make_house(style="longhouse")),
        ModuleSpec("house_forest", "Forest house generator variant", lambda: make_house(style="forest")),
        ModuleSpec("field_wheat", "Fenced wheat field", lambda: make_field(crop="wheat")),
        ModuleSpec("field_carrot", "Fenced carrot field", lambda: make_field(crop="carrot")),
        ModuleSpec("orchard", "Spaced orchard", lambda: make_orchard()),
        ModuleSpec("dock", "Wooden pier", lambda: dock()),
        ModuleSpec("well", "Stone well", well),
        ModuleSpec("statue", "Winged guardian statue", statue),
        ModuleSpec("cart", "Wooden cargo cart", cart),
        ModuleSpec("lantern_post", "Roadside lamppost", lantern_post),
    ]


# A site kind can map to several exported variants.  The index is the stable
# per-kind site index, so selection and placement choose the same module.
SITE_MODULE_IDS: dict[str, tuple[str, ...]] = {
    "capital": ("capital",),
    "castle": ("castle_vaeloria",),
    "cathedral": ("cathedral_aeria",),
    "small_town": ("small_town",),
    "fort": ("fort",),
    "windmill": ("windmill", "windmill_large"),
    "watchtower": ("watchtower",),
    "village": (
        "village_farm", "village_fisher", "village_vineyard",
        "village_miner", "village_rancher", "village_forest",
    ),
    "ruins": ("ruins",),
    "landmark": ("crystal_tower", "giant_tree", "statue"),
}


def module_for_site(kind: str, index: int) -> str:
    """Return the deterministic module variant for a zero-based site index."""
    try:
        modules = SITE_MODULE_IDS[kind]
    except KeyError as exc:
        raise ValueError(f"unknown site kind: {kind}") from exc
    if index < 0:
        raise ValueError("site index must be non-negative")
    return modules[index % len(modules)]


@lru_cache(maxsize=None)
def module_size(module_id: str) -> tuple[int, int, int]:
    """Return the factory's ``(width, height, depth)`` in blocks."""
    for spec in module_specs():
        if spec.id == module_id:
            return tuple(int(value) for value in spec.factory().size)
    raise ValueError(f"unknown module id: {module_id}")


@lru_cache(maxsize=None)
def site_footprint(kind: str, index: int = 0) -> tuple[int, int]:
    """Return unrotated ``(width, depth)`` for a site's selected module."""
    width, _height, depth = module_size(module_for_site(kind, index))
    return width, depth
