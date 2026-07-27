from __future__ import annotations

import numpy as np


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert uint8/float RGB values in sRGB to CIE Lab (D65)."""
    arr = np.asarray(rgb, dtype=np.float64)
    if arr.shape[-1] != 3:
        raise ValueError("Expected RGB array with final dimension 3")
    if arr.max(initial=0) > 1.0:
        arr = arr / 255.0

    linear = np.where(
        arr <= 0.04045,
        arr / 12.92,
        ((arr + 0.055) / 1.055) ** 2.4,
    )
    matrix = np.asarray(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = linear @ matrix.T
    xyz = xyz / np.asarray([0.95047, 1.00000, 1.08883])

    delta = 6 / 29
    threshold = delta ** 3
    f = np.where(xyz > threshold, np.cbrt(xyz), xyz / (3 * delta * delta) + 4 / 29)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def nearest_palette_indices(
    pixels_rgb: np.ndarray,
    palette_rgb: np.ndarray,
    *,
    batch_size: int = 65536,
) -> tuple[np.ndarray, np.ndarray]:
    """Return nearest palette index and DeltaE76 distance for each pixel."""
    pixels = np.asarray(pixels_rgb)
    palette = np.asarray(palette_rgb)
    if palette.size == 0:
        raise ValueError("Palette cannot be empty")
    original_shape = pixels.shape[:-1]
    flat = pixels.reshape(-1, 3)
    palette_lab = srgb_to_lab(palette.reshape(-1, 3))
    indices = np.empty(flat.shape[0], dtype=np.int32)
    distances = np.empty(flat.shape[0], dtype=np.float64)

    for start in range(0, flat.shape[0], batch_size):
        chunk = srgb_to_lab(flat[start:start + batch_size])
        diff = chunk[:, None, :] - palette_lab[None, :, :]
        dist2 = np.sum(diff * diff, axis=2)
        best = np.argmin(dist2, axis=1)
        indices[start:start + len(chunk)] = best
        distances[start:start + len(chunk)] = np.sqrt(dist2[np.arange(len(chunk)), best])

    return indices.reshape(original_shape), distances.reshape(original_shape)


def rgb_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    values = srgb_to_lab(np.asarray([a, b], dtype=np.uint8))
    return float(np.linalg.norm(values[0] - values[1]))
