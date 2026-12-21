"""Small dependency-free voxel preview renderer used by the previewer."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from core.builder import BlockVolume
from tools.previewer import block_color, _shade as shade
from tools.preview_text import draw_title, layout_title


def render_isometric(volume: BlockVolume, path: str | Path, title: str | None = None, scale: int = 3) -> Path:
    """Render exposed voxel faces with an orthographic isometric projection.

    Only +X, +Y, and +Z faces are camera-facing for this projection.  Faces
    are sorted by their average x+y+z depth, far to near.  This is a schematic
    preview, not a texture-complete Minecraft renderer.
    """
    if scale < 1:
        raise ValueError("scale must be positive")
    data = volume.data
    width, height, depth = volume.size
    faces: list[tuple[float, list[tuple[float, float]], tuple[int, int, int]]] = []

    def project(x: float, y: float, z: float) -> tuple[float, float]:
        return ((x - z) * scale, (x + z) * scale / 2.0 - y * scale)

    def add_face(block: tuple[int, int, int], vertices: list[tuple[int, int, int]], color: tuple[int, int, int]) -> None:
        points = [project(*vertex) for vertex in vertices]
        depth_key = sum(sum(vertex) for vertex in vertices) / len(vertices)
        faces.append((depth_key, points, color))

    for x, y, z in np.argwhere(data != 0):
        x, y, z = int(x), int(y), int(z)
        value = volume.palette[int(data[x, y, z])]
        color = block_color(value)
        # Top (+Y), right (+X), and left/front (+Z) faces.  A face is emitted
        # only when its neighboring block is air or outside the module.
        if y + 1 >= height or data[x, y + 1, z] == 0:
            add_face((x, y, z), [(x, y + 1, z), (x + 1, y + 1, z), (x + 1, y + 1, z + 1), (x, y + 1, z + 1)], shade(color, 1.0))
        if x + 1 >= width or data[x + 1, y, z] == 0:
            add_face((x, y, z), [(x + 1, y, z), (x + 1, y + 1, z), (x + 1, y + 1, z + 1), (x + 1, y, z + 1)], shade(color, 0.72))
        if z + 1 >= depth or data[x, y, z + 1] == 0:
            add_face((x, y, z), [(x, y, z + 1), (x + 1, y, z + 1), (x + 1, y + 1, z + 1), (x, y + 1, z + 1)], shade(color, 0.52))
    if not faces:
        raise ValueError("cannot render an empty volume")
    all_points = [point for _, points, _ in faces for point in points]
    min_x = min(point[0] for point in all_points) - 12
    max_x = max(point[0] for point in all_points) + 12
    min_y = min(point[1] for point in all_points) - 12
    max_y = max(point[1] for point in all_points) + 12
    title_text = title or f"Aeria isometric | {volume.non_air_count()} blocks"
    content_width, content_height = int(max_x - min_x), int(max_y - min_y)
    canvas_width, canvas_height = max(content_width, 360), max(content_height, 140)
    title_layout = layout_title(title_text, canvas_width)
    image = Image.new("RGB", (canvas_width, canvas_height + title_layout.band_height), (20, 24, 30))
    draw = ImageDraw.Draw(image)
    offset_x = (canvas_width - content_width) // 2 - min_x
    offset_y = title_layout.band_height + (canvas_height - content_height) // 2 - min_y
    # Stable secondary ordering makes repeated builds deterministic.
    faces.sort(key=lambda face: (face[0], face[1][0][1], face[1][0][0]))
    for _, points, color in faces:
        draw.polygon([(x + offset_x, y + offset_y) for x, y in points], fill=color)
    draw_title(image, title_text, title_layout)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)
    return destination
