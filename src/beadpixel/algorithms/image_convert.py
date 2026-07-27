from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageCms, ImageOps

from beadpixel.algorithms.color import nearest_palette_indices
from beadpixel.constants import EMPTY_CELL
from beadpixel.models import Palette, Pattern


@dataclass(slots=True)
class ConversionOptions:
    sampling: str = "box"  # nearest | box | dominant
    dither: bool = False
    cleanup_isolated: bool = True
    alpha_threshold: int = 16
    crop_mode: str = "cover"  # cover | contain


def normalize_to_srgb(image: Image.Image) -> Image.Image:
    """Normalize a Pillow image to sRGB when a usable ICC profile exists."""
    image = ImageOps.exif_transpose(image)
    icc = image.info.get("icc_profile")
    if not icc:
        return image.convert("RGBA")
    try:
        source = ImageCms.ImageCmsProfile(__import__("io").BytesIO(icc))
        target = ImageCms.createProfile("sRGB")
        rgb = image.convert("RGB")
        converted = ImageCms.profileToProfile(rgb, source, target, outputMode="RGB")
        alpha = image.getchannel("A") if "A" in image.getbands() else None
        converted = converted.convert("RGBA")
        if alpha is not None:
            converted.putalpha(alpha)
        return converted
    except Exception:
        return image.convert("RGBA")


def _fit_image(image: Image.Image, width: int, height: int, sampling: str, crop_mode: str) -> Image.Image:
    resample = Image.Resampling.NEAREST if sampling == "nearest" else Image.Resampling.BOX
    if crop_mode == "contain":
        fitted = ImageOps.contain(image, (width, height), method=resample)
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        x = (width - fitted.width) // 2
        y = (height - fitted.height) // 2
        canvas.alpha_composite(fitted, (x, y))
        return canvas
    return ImageOps.fit(image, (width, height), method=resample, centering=(0.5, 0.5))


def _dominant_sample(image: Image.Image, width: int, height: int, crop_mode: str) -> Image.Image:
    # First produce a moderately sized, correctly cropped image, then choose the
    # most frequent reduced RGB bucket within each target cell.
    scale = 12
    work = _fit_image(image, width * scale, height * scale, "box", crop_mode)
    arr = np.asarray(work.convert("RGBA"), dtype=np.uint8)
    output = np.zeros((height, width, 4), dtype=np.uint8)
    for y in range(height):
        for x in range(width):
            cell = arr[y * scale:(y + 1) * scale, x * scale:(x + 1) * scale]
            visible = cell.reshape(-1, 4)
            visible = visible[visible[:, 3] >= 16]
            if len(visible) == 0:
                continue
            buckets = (visible[:, :3] // 16).astype(np.int32)
            keys, counts = np.unique(buckets, axis=0, return_counts=True)
            bucket = keys[np.argmax(counts)]
            members = visible[np.all(buckets == bucket, axis=1), :3]
            output[y, x, :3] = np.median(members, axis=0)
            output[y, x, 3] = 255
    return Image.fromarray(output, "RGBA")


def _floyd_steinberg(rgb: np.ndarray, palette_rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    work = rgb.astype(np.float64).copy()
    height, width, _ = work.shape
    result = np.full((height, width), -1, dtype=np.int32)
    palette = palette_rgb.astype(np.float64)
    for y in range(height):
        x_range = range(width) if y % 2 == 0 else range(width - 1, -1, -1)
        direction = 1 if y % 2 == 0 else -1
        for x in x_range:
            if alpha[y, x] == 0:
                continue
            pixel = np.clip(work[y, x], 0, 255)
            idx = int(np.argmin(np.sum((palette - pixel) ** 2, axis=1)))
            result[y, x] = idx
            error = pixel - palette[idx]
            neighbors = [
                (x + direction, y, 7 / 16),
                (x - direction, y + 1, 3 / 16),
                (x, y + 1, 5 / 16),
                (x + direction, y + 1, 1 / 16),
            ]
            for nx, ny, weight in neighbors:
                if 0 <= nx < width and 0 <= ny < height and alpha[ny, nx] != 0:
                    work[ny, nx] += error * weight
    return result


def cleanup_isolated_cells(cells: np.ndarray, passes: int = 1) -> np.ndarray:
    result = cells.copy()
    height, width = result.shape
    for _ in range(max(0, passes)):
        original = result.copy()
        for y in range(height):
            for x in range(width):
                current = original[y, x]
                if current < 0:
                    continue
                neighbors = []
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < height and 0 <= nx < width and original[ny, nx] >= 0:
                        neighbors.append(int(original[ny, nx]))
                if len(neighbors) < 3 or current in neighbors:
                    continue
                values, counts = np.unique(neighbors, return_counts=True)
                best_pos = int(np.argmax(counts))
                if counts[best_pos] >= 3:
                    result[y, x] = int(values[best_pos])
    return result


def convert_image_to_pattern(
    image: Image.Image,
    width: int,
    height: int,
    palette: Palette,
    options: ConversionOptions | None = None,
) -> Pattern:
    options = options or ConversionOptions()
    normalized = normalize_to_srgb(image)
    if options.sampling == "dominant":
        sampled = _dominant_sample(normalized, width, height, options.crop_mode)
    else:
        sampled = _fit_image(normalized, width, height, options.sampling, options.crop_mode)
    rgba = np.asarray(sampled.convert("RGBA"), dtype=np.uint8)
    alpha_mask = rgba[..., 3] >= options.alpha_threshold

    enabled_rgb = palette.rgb_array(enabled_only=True)
    enabled_to_full = palette.enabled_to_full_indices()
    if len(enabled_rgb) == 0:
        raise ValueError("No enabled colors in the selected palette")

    if options.dither:
        local_indices = _floyd_steinberg(rgba[..., :3], enabled_rgb, alpha_mask.astype(np.uint8))
    else:
        local_indices, _ = nearest_palette_indices(rgba[..., :3], enabled_rgb)
        local_indices = local_indices.astype(np.int32)
        local_indices[~alpha_mask] = -1

    cells = np.full((height, width), EMPTY_CELL, dtype=np.int32)
    visible = local_indices >= 0
    cells[visible] = enabled_to_full[local_indices[visible]]
    if options.cleanup_isolated:
        cells = cleanup_isolated_cells(cells)
    return Pattern(width, height, cells)
