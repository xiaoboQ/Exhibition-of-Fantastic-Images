import numpy as np

from beadpixel.algorithms.color import nearest_palette_indices, srgb_to_lab


def test_srgb_to_lab_reference_ranges():
    lab = srgb_to_lab(np.asarray([[255, 255, 255], [0, 0, 0], [255, 0, 0]], dtype=np.uint8))
    assert np.allclose(lab[0], [100, 0, 0], atol=0.02)
    assert np.allclose(lab[1], [0, 0, 0], atol=0.02)
    assert 52 < lab[2, 0] < 54


def test_nearest_palette_indices():
    pixels = np.asarray([[[250, 10, 10], [10, 10, 245]]], dtype=np.uint8)
    palette = np.asarray([[255, 0, 0], [0, 0, 255]], dtype=np.uint8)
    indices, distances = nearest_palette_indices(pixels, palette)
    assert indices.tolist() == [[0, 1]]
    assert np.all(distances >= 0)
