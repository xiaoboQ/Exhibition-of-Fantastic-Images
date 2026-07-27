import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage

from beadpixel.models import Palette
from beadpixel.ui.palette_widget import extract_solid_color_from_image


def test_empty_palette_is_supported_for_editing():
    palette = Palette("palette:test", "空白色盘", [])

    assert palette.colors == []
    assert palette.rgb_array().shape == (0, 3)


def test_extract_solid_color_from_image_accepts_uniform_image():
    image = QImage(24, 24, QImage.Format_RGBA8888)
    image.fill(QColor(18, 120, 210))

    assert extract_solid_color_from_image(image) == (18, 120, 210)


def test_extract_solid_color_from_image_rejects_messy_image():
    image = QImage(24, 24, QImage.Format_RGBA8888)
    for y in range(image.height()):
        for x in range(image.width()):
            value = np.random.default_rng(x + y * image.width()).integers(0, 256, size=3)
            image.setPixelColor(x, y, QColor(int(value[0]), int(value[1]), int(value[2])))

    with pytest.raises(ValueError):
        extract_solid_color_from_image(image)
