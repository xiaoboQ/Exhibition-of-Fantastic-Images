from pathlib import Path

import numpy as np

from beadpixel.models import Palette, PaletteColor, Pattern, Project
from beadpixel.palette_io import load_palette_csv, load_palette_json, save_palette_csv, save_palette_json
from beadpixel.project_io import load_project, save_project


def sample_palette():
    return Palette(
        "test:palette", "测试色盘",
        [
            PaletteColor("A", "黑", (0, 0, 0)),
            PaletteColor("B", "白", (255, 255, 255)),
        ],
    )


def test_project_roundtrip(tmp_path: Path):
    pattern = Pattern(2, 2, np.asarray([[0, 1], [-1, 0]], dtype=np.int32))
    project = Project("测试项目", sample_palette(), pattern, source_image_png=None)
    path = tmp_path / "test.beadproj"
    save_project(project, path)
    loaded = load_project(path)
    assert loaded.name == project.name
    assert loaded.palette.colors[1].rgb == (255, 255, 255)
    assert np.array_equal(loaded.pattern.cells, pattern.cells)


def test_palette_json_and_csv_roundtrip(tmp_path: Path):
    palette = sample_palette()
    json_path = tmp_path / "palette.beadpalette"
    csv_path = tmp_path / "palette.csv"
    save_palette_json(palette, json_path)
    save_palette_csv(palette, csv_path)
    from_json = load_palette_json(json_path)
    from_csv = load_palette_csv(csv_path)
    assert [c.rgb for c in from_json.colors] == [c.rgb for c in palette.colors]
    assert [c.rgb for c in from_csv.colors] == [c.rgb for c in palette.colors]
