"""Small synthetic terrain for offline tests and clearly labelled previews.

This is NOT a vanilla world generator and is never used to produce output/world.
It exists so road/site/preview code can be exercised without a Minecraft server.
"""
from __future__ import annotations

import numpy as np

from core.config import KingdomConfig
from core.noise import random_for, value_noise_2d
from core.terrain_adapt import TerrainGrid


def make_demo_grid(size: int = 512, sample_step: int = 4) -> tuple[TerrainGrid, KingdomConfig]:
    """Create a deterministic synthetic height/biome/water grid for demos."""
    if size < 256 or size > 2048 or sample_step <= 0:
        raise ValueError("invalid demo dimensions")
    config = KingdomConfig(seed=184729, kingdom_size=size, margin=max(32, size // 8), origin_x=0, origin_z=0)
    count = size // sample_step
    axis = np.arange(count, dtype=np.float32) * sample_step
    x, z = np.meshgrid(axis, axis, indexing="ij")
    nx, nz = x / size, z / size
    broad = value_noise_2d(x, z, config.seed, scale=95.0)
    detail = value_noise_2d(x, z, config.seed + 17, scale=23.0)
    heights = 72.0 + broad * 7.0 + detail * 2.0
    # A broad natural-looking plateau for the capital, a separate castle hill,
    # a mountain, and a lake basin.  These are synthetic demo features only.
    plateau = np.exp(-(((nx - 0.43) / 0.16) ** 2 + ((nz - 0.55) / 0.14) ** 2) * 2.0)
    heights = heights * (1 - plateau * 0.75) + 82.0 * plateau * 0.75
    castle_hill = np.exp(-(((nx - 0.70) / 0.105) ** 2 + ((nz - 0.30) / 0.12) ** 2) * 2.0)
    heights += castle_hill * 40.0
    mountain = np.exp(-(((nx - 0.18) / 0.12) ** 2 + ((nz - 0.82) / 0.13) ** 2) * 2.0)
    heights += mountain * 55.0
    lake = np.exp(-(((nx - 0.25) / 0.13) ** 2 + ((nz - 0.30) / 0.10) ** 2) * 2.0)
    heights -= lake * 24.0
    heights = np.clip(heights, 45.0, 190.0).astype(np.float32)
    water = (heights < 59.0) & (lake > 0.18)
    heights[water] = np.minimum(heights[water], 58.0)
    forest_noise = value_noise_2d(x, z, config.seed + 91, scale=70.0)
    forest = forest_noise > 0.12
    rng = random_for(config.seed, "demo-trees")
    trees = np.where(forest, rng.random((count, count)) * 0.85 + 0.15, rng.random((count, count)) * 0.08).astype(np.float32)
    trees[water] = 0.0
    biomes = np.full((count, count), "minecraft:plains", dtype=object)
    biomes[forest] = "minecraft:forest"
    biomes[heights > 125] = "minecraft:windswept_hills"
    biomes[heights > 155] = "minecraft:stony_peaks"
    biomes[water] = "minecraft:lake"
    return TerrainGrid(heights, water, biomes, trees, origin_x=0, origin_z=0, sample_step=sample_step), config
