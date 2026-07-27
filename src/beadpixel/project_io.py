from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from PIL import Image

from beadpixel.constants import APP_VERSION
from beadpixel.models import Palette, Pattern, Project


def _preview_png(project: Project, scale: int = 16) -> bytes:
    width, height = project.pattern.width, project.pattern.height
    image = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            idx = int(project.pattern.cells[y, x])
            if idx >= 0 and idx < len(project.palette.colors):
                pixels[x, y] = (*project.palette.colors[idx].rgb, 255)
    image = image.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def save_project(project: Project, path: str | Path) -> None:
    project.validate_palette_references()
    project.touch()
    manifest = {
        "format": "beadpixel-project",
        "formatVersion": 1,
        "applicationVersion": APP_VERSION,
        "projectId": project.project_id,
        "name": project.name,
        "createdAt": project.created_at,
        "modifiedAt": project.modified_at,
        "sourceImageName": project.source_image_name,
        "referenceOpacity": project.reference_opacity,
        "metadata": project.metadata,
    }
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr("palette.json", json.dumps(project.palette.to_dict(), ensure_ascii=False, indent=2))
        archive.writestr("pattern.json", json.dumps(project.pattern.to_dict(), ensure_ascii=False))
        archive.writestr("preview.png", _preview_png(project))
        if project.source_image_png:
            archive.writestr("source.png", project.source_image_png)


def load_project(path: str | Path) -> Project:
    with zipfile.ZipFile(path, "r") as archive:
        manifest = json.loads(archive.read("manifest.json"))
        palette = Palette.from_dict(json.loads(archive.read("palette.json")))
        pattern = Pattern.from_dict(json.loads(archive.read("pattern.json")))
        source = archive.read("source.png") if "source.png" in archive.namelist() else None
    project = Project(
        project_id=str(manifest.get("projectId", "project:imported")),
        name=str(manifest.get("name", Path(path).stem)),
        palette=palette,
        pattern=pattern,
        source_image_png=source,
        source_image_name=manifest.get("sourceImageName"),
        reference_opacity=float(manifest.get("referenceOpacity", 0.35)),
        created_at=str(manifest.get("createdAt", "")),
        modified_at=str(manifest.get("modifiedAt", "")),
        metadata=dict(manifest.get("metadata", {})),
    )
    project.validate_palette_references()
    return project
