from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import numpy as np

from beadpixel.constants import DEFAULT_BOARD_HEIGHT, DEFAULT_BOARD_WIDTH, EMPTY_CELL


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_rgb(rgb: tuple[int, int, int] | list[int]) -> tuple[int, int, int]:
    if len(rgb) != 3:
        raise ValueError("RGB must contain exactly three channels")
    out = tuple(int(max(0, min(255, value))) for value in rgb)
    return out  # type: ignore[return-value]


@dataclass(slots=True)
class PaletteColor:
    id: str
    name: str
    rgb: tuple[int, int, int]
    enabled: bool = True
    source_type: str = "MANUAL"
    official_code: str | None = None
    aliases: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.rgb = normalize_rgb(self.rgb)
        if not self.id.strip():
            raise ValueError("Palette color id cannot be empty")

    @property
    def hex(self) -> str:
        return "#{:02X}{:02X}{:02X}".format(*self.rgb)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "rgb": list(self.rgb),
            "hex": self.hex,
            "enabled": self.enabled,
            "sourceType": self.source_type,
            "officialCode": self.official_code,
            "aliases": list(self.aliases),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PaletteColor":
        rgb = data.get("rgb")
        if rgb is None and data.get("hex"):
            text = str(data["hex"]).lstrip("#")
            if len(text) != 6:
                raise ValueError(f"Invalid color hex: {data['hex']}")
            rgb = [int(text[i:i+2], 16) for i in (0, 2, 4)]
        if rgb is None:
            raise ValueError("Color must provide rgb or hex")
        return cls(
            id=str(data["id"]),
            name=str(data.get("name") or data["id"]),
            rgb=normalize_rgb(rgb),
            enabled=bool(data.get("enabled", True)),
            source_type=str(data.get("sourceType", data.get("source_type", "MANUAL"))),
            official_code=data.get("officialCode", data.get("official_code")),
            aliases=list(data.get("aliases", [])),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass(slots=True)
class Palette:
    id: str
    name: str
    colors: list[PaletteColor]
    source_type: str = "MANUAL"
    version: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        ids = [color.id for color in self.colors]
        if len(ids) != len(set(ids)):
            raise ValueError("Palette contains duplicate color ids")

    @property
    def enabled_colors(self) -> list[PaletteColor]:
        return [color for color in self.colors if color.enabled]

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "beadpixel-palette",
            "formatVersion": 1,
            "id": self.id,
            "name": self.name,
            "sourceType": self.source_type,
            "version": self.version,
            "metadata": dict(self.metadata),
            "colors": [color.to_dict() for color in self.colors],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Palette":
        return cls(
            id=str(data.get("id") or f"palette:{uuid4()}"),
            name=str(data.get("name") or "未命名色盘"),
            source_type=str(data.get("sourceType", data.get("source_type", "MANUAL"))),
            version=int(data.get("version", 1)),
            metadata=dict(data.get("metadata", {})),
            colors=[PaletteColor.from_dict(item) for item in data.get("colors", [])],
        )

    def rgb_array(self, enabled_only: bool = True) -> np.ndarray:
        colors = self.enabled_colors if enabled_only else self.colors
        if not colors:
            return np.empty((0, 3), dtype=np.uint8)
        return np.asarray([color.rgb for color in colors], dtype=np.uint8)

    def enabled_to_full_indices(self) -> np.ndarray:
        return np.asarray([i for i, color in enumerate(self.colors) if color.enabled], dtype=np.int32)


@dataclass(slots=True)
class Pattern:
    width: int
    height: int
    cells: np.ndarray

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Pattern dimensions must be positive")
        arr = np.asarray(self.cells, dtype=np.int32)
        if arr.shape != (self.height, self.width):
            raise ValueError(
                f"Pattern shape {arr.shape} does not match {(self.height, self.width)}"
            )
        self.cells = arr

    @classmethod
    def blank(cls, width: int = DEFAULT_BOARD_WIDTH, height: int = DEFAULT_BOARD_HEIGHT) -> "Pattern":
        return cls(width, height, np.full((height, width), EMPTY_CELL, dtype=np.int32))

    def resized(self, width: int, height: int) -> "Pattern":
        result = np.full((height, width), EMPTY_CELL, dtype=np.int32)
        copy_h = min(height, self.height)
        copy_w = min(width, self.width)
        result[:copy_h, :copy_w] = self.cells[:copy_h, :copy_w]
        return Pattern(width, height, result)

    def usage_counts(self) -> dict[int, int]:
        values, counts = np.unique(self.cells[self.cells >= 0], return_counts=True)
        return {int(v): int(c) for v, c in zip(values, counts, strict=True)}

    def to_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "cells": self.cells.reshape(-1).tolist(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Pattern":
        width = int(data["width"])
        height = int(data["height"])
        cells = np.asarray(data["cells"], dtype=np.int32).reshape(height, width)
        return cls(width, height, cells)


@dataclass(slots=True)
class Project:
    name: str
    palette: Palette
    pattern: Pattern
    project_id: str = field(default_factory=lambda: f"project:{uuid4()}")
    source_image_png: bytes | None = None
    source_image_name: str | None = None
    reference_opacity: float = 0.35
    created_at: str = field(default_factory=utc_now_iso)
    modified_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def touch(self) -> None:
        self.modified_at = utc_now_iso()

    def validate_palette_references(self) -> None:
        if np.any(self.pattern.cells >= len(self.palette.colors)):
            raise ValueError("Pattern references a color outside the project palette")
        if np.any(self.pattern.cells < EMPTY_CELL):
            raise ValueError("Pattern contains invalid negative color indices")
