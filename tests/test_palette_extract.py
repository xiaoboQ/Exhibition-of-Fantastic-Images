import numpy as np
from PIL import Image

from beadpixel.algorithms.palette_extract import extract_grid_palette, extract_palette_kmeans


def test_grid_palette_row_major_order():
    image = Image.new("RGB", (40, 20))
    arr = np.asarray(image).copy()
    arr[:10, :20] = [255, 0, 0]
    arr[:10, 20:] = [0, 255, 0]
    arr[10:, :20] = [0, 0, 255]
    arr[10:, 20:] = [255, 255, 255]
    colors = extract_grid_palette(Image.fromarray(arr), 2, 2)
    assert [item.rgb for item in colors] == [
        (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)
    ]


def test_kmeans_reproducible_and_finds_two_colors():
    image = Image.new("RGB", (40, 20))
    arr = np.asarray(image).copy()
    arr[:, :20] = [240, 20, 20]
    arr[:, 20:] = [20, 20, 240]
    image = Image.fromarray(arr)
    first = extract_palette_kmeans(image, 2, seed=11)
    second = extract_palette_kmeans(image, 2, seed=11)
    assert [item.rgb for item in first] == [item.rgb for item in second]
    colors = {item.rgb for item in first}
    assert (240, 20, 20) in colors
    assert (20, 20, 240) in colors
