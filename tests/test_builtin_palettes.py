from beadpixel.builtin_palettes import load_mard_palette
from beadpixel.ui.main_window import load_builtin_palette


def test_mard_palette_contains_expected_codes():
    palette = load_mard_palette()
    colors = {color.id: color for color in palette.colors}
    assert len(palette.colors) == 291
    assert colors["H16"].hex == "#1D1414"
    assert colors["F19"].hex == "#C1444A"


def test_basic_palette_still_loads():
    palette = load_builtin_palette("basic_32.json")
    assert palette.name == "基础 32 色"
    assert len(palette.colors) == 32
