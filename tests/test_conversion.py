import numpy as np
from PIL import Image

from beadpixel.algorithms.image_convert import ConversionOptions, convert_image_to_pattern
from beadpixel.models import Palette, PaletteColor


def test_conversion_references_only_palette_or_empty():
    palette = Palette(
        "test", "test",
        [
            PaletteColor("R", "red", (255, 0, 0)),
            PaletteColor("B", "blue", (0, 0, 255)),
        ],
    )
    image = Image.new("RGBA", (16, 16), (250, 10, 10, 255))
    pattern = convert_image_to_pattern(
        image, 8, 8, palette,
        ConversionOptions(sampling="box", dither=False, cleanup_isolated=False),
    )
    assert pattern.cells.shape == (8, 8)
    assert set(np.unique(pattern.cells)).issubset({-1, 0, 1})
    assert np.all(pattern.cells == 0)
