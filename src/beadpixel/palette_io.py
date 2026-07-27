from __future__ import annotations

import csv
import json
from pathlib import Path
from uuid import uuid4

from beadpixel.models import Palette, PaletteColor


def load_palette_json(path: str | Path) -> Palette:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Palette.from_dict(data)


def save_palette_json(palette: Palette, path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(palette.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_palette_csv(path: str | Path, *, name: str | None = None) -> Palette:
    colors: list[PaletteColor] = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header")
        for index, row in enumerate(reader, start=1):
            code = (row.get("id") or row.get("code") or row.get("temporary_code") or f"COL-{index:03d}").strip()
            color_name = (row.get("name") or code).strip()
            if row.get("hex"):
                text = row["hex"].strip().lstrip("#")
                rgb = tuple(int(text[i:i+2], 16) for i in (0, 2, 4))
            else:
                rgb = (int(row["r"]), int(row["g"]), int(row["b"]))
            enabled_text = str(row.get("enabled", "true")).strip().lower()
            colors.append(
                PaletteColor(
                    id=code,
                    name=color_name,
                    rgb=rgb,
                    enabled=enabled_text not in {"0", "false", "no", "否"},
                    source_type=str(row.get("sourceType") or row.get("source") or "CSV"),
                    official_code=row.get("officialCode") or row.get("official_code") or None,
                )
            )
    return Palette(
        id=f"csv:{uuid4()}",
        name=name or Path(path).stem,
        colors=colors,
        source_type="CSV",
    )


def save_palette_csv(palette: Palette, path: str | Path) -> None:
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["order", "id", "name", "hex", "r", "g", "b", "enabled", "sourceType", "officialCode"])
        for index, color in enumerate(palette.colors, start=1):
            writer.writerow(
                [
                    index,
                    color.id,
                    color.name,
                    color.hex,
                    *color.rgb,
                    color.enabled,
                    color.source_type,
                    color.official_code or "",
                ]
            )
