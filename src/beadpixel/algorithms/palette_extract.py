from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import cv2
import numpy as np
from PIL import Image

from beadpixel.models import Palette, PaletteColor


@dataclass(slots=True)
class ExtractedColor:
    rgb: tuple[int, int, int]
    frequency: int


def _image_rgba(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("RGBA"), dtype=np.uint8)


def extract_palette_kmeans(
    image: Image.Image,
    color_count: int,
    *,
    max_samples: int = 120_000,
    seed: int = 7,
    alpha_threshold: int = 8,
) -> list[ExtractedColor]:
    if color_count < 1 or color_count > 256:
        raise ValueError("color_count must be between 1 and 256")

    rgba = _image_rgba(image).reshape(-1, 4)
    pixels = rgba[rgba[:, 3] >= alpha_threshold, :3]
    if len(pixels) == 0:
        raise ValueError("Image has no visible pixels")

    if len(pixels) > max_samples:
        rng = np.random.default_rng(seed)
        sampled = pixels[rng.choice(len(pixels), max_samples, replace=False)]
    else:
        sampled = pixels

    unique = np.unique(sampled, axis=0)
    k = min(color_count, len(unique))
    data = sampled.astype(np.float32)
    cv2.setRNGSeed(seed)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 80, 0.2)
    _compactness, labels, centers = cv2.kmeans(
        data,
        k,
        None,
        criteria,
        5,
        cv2.KMEANS_PP_CENTERS,
    )
    counts = np.bincount(labels.reshape(-1), minlength=k)
    order = np.argsort(-counts)

    result: list[ExtractedColor] = []
    seen: set[tuple[int, int, int]] = set()
    for idx in order:
        rgb = tuple(int(v) for v in np.clip(np.rint(centers[idx]), 0, 255))
        if rgb in seen:
            continue
        seen.add(rgb)
        result.append(ExtractedColor(rgb=rgb, frequency=int(counts[idx])))
    return result


def extract_grid_palette(
    image: Image.Image,
    rows: int,
    columns: int,
    *,
    crop: tuple[int, int, int, int] | None = None,
    sample_ratio: float = 0.58,
    deduplicate: bool = False,
) -> list[ExtractedColor]:
    if rows < 1 or columns < 1:
        raise ValueError("rows and columns must be positive")
    if not 0.1 <= sample_ratio <= 1.0:
        raise ValueError("sample_ratio must be in [0.1, 1.0]")

    rgb_image = image.convert("RGB")
    if crop is not None:
        rgb_image = rgb_image.crop(crop)
    arr = np.asarray(rgb_image, dtype=np.uint8)
    height, width, _ = arr.shape
    result: list[ExtractedColor] = []
    seen: set[tuple[int, int, int]] = set()

    for row in range(rows):
        y0 = round(row * height / rows)
        y1 = round((row + 1) * height / rows)
        for col in range(columns):
            x0 = round(col * width / columns)
            x1 = round((col + 1) * width / columns)
            cell = arr[y0:y1, x0:x1]
            if cell.size == 0:
                continue
            margin_y = int(cell.shape[0] * (1 - sample_ratio) / 2)
            margin_x = int(cell.shape[1] * (1 - sample_ratio) / 2)
            core = cell[
                margin_y:max(margin_y + 1, cell.shape[0] - margin_y),
                margin_x:max(margin_x + 1, cell.shape[1] - margin_x),
            ]
            flat = core.reshape(-1, 3)
            rgb = tuple(int(v) for v in np.median(flat, axis=0).round())
            if deduplicate and rgb in seen:
                continue
            seen.add(rgb)
            result.append(ExtractedColor(rgb=rgb, frequency=len(flat)))
    return result


def make_palette(
    colors: Iterable[ExtractedColor],
    *,
    name: str,
    palette_id: str,
    source_type: str,
    code_prefix: str = "COL",
    metadata: dict | None = None,
) -> Palette:
    palette_colors = [
        PaletteColor(
            id=f"{code_prefix}-{index:03d}",
            name=f"颜色 {index:03d}",
            rgb=item.rgb,
            source_type=source_type,
            metadata={"frequency": item.frequency},
        )
        for index, item in enumerate(colors, start=1)
    ]
    if not palette_colors:
        raise ValueError("No colors were extracted")
    return Palette(
        id=palette_id,
        name=name,
        colors=palette_colors,
        source_type=source_type,
        metadata=metadata or {},
    )
