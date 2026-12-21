"""Shared, deterministic title layout for schematic preview images."""
from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class TitleLayout:
    lines: tuple[str, ...]
    font: ImageFont.ImageFont
    line_height: int
    band_height: int


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow versions before scalable default fonts.
        return ImageFont.load_default()


def _wrap(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    """Wrap on words, splitting an unusually long word when necessary."""
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if probe.textlength(candidate, font=font) <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
            current = ""
        chunk = ""
        for character in word:
            candidate = chunk + character
            if chunk and probe.textlength(candidate, font=font) > max_width:
                lines.append(chunk)
                chunk = character
            else:
                chunk = candidate
        current = chunk
    if current:
        lines.append(current)
    return lines or [""]


def layout_title(title: str, width: int, max_lines: int = 2) -> TitleLayout:
    """Choose a readable font and a fixed band height for ``title``."""
    max_width = max(40, width - 16)
    for size in (18, 16, 14, 12, 10):
        font = _font(size)
        lines = _wrap(title, font, max_width)
        if len(lines) <= max_lines:
            break
    else:
        font = _font(10)
        lines = _wrap(title, font, max_width)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        last = lines[-1]
        while last and probe.textlength(last + "...", font=font) > max_width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "..."
    bbox = font.getbbox("Ag")
    line_height = max(14, bbox[3] - bbox[1] + 5)
    band_height = max(30, len(lines) * line_height + 12)
    return TitleLayout(tuple(lines), font, line_height, band_height)


def draw_title(
    image: Image.Image,
    title: str,
    layout: TitleLayout,
    offset_y: int = 0,
) -> None:
    """Draw a previously laid-out title without changing the model canvas."""
    draw = ImageDraw.Draw(image)
    for index, line in enumerate(layout.lines):
        draw.text((8, offset_y + 6 + index * layout.line_height), line, font=layout.font, fill=(240, 240, 235))
