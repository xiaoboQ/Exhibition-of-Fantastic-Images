from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QMarginsF, QRectF
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

from beadpixel.models import Project


def render_pattern_image(
    project: Project,
    *,
    cell_size: int = 24,
    show_grid: bool = True,
    show_codes: bool = False,
) -> Image.Image:
    width = project.pattern.width * cell_size
    height = project.pattern.height * cell_size
    image = Image.new("RGBA", (width, height), (250, 249, 245, 255))
    draw = ImageDraw.Draw(image)
    for y in range(project.pattern.height):
        for x in range(project.pattern.width):
            idx = int(project.pattern.cells[y, x])
            x0, y0 = x * cell_size, y * cell_size
            x1, y1 = x0 + cell_size, y0 + cell_size
            if 0 <= idx < len(project.palette.colors):
                color = project.palette.colors[idx]
                draw.rectangle((x0, y0, x1, y1), fill=(*color.rgb, 255))
                if show_codes and cell_size >= 20:
                    text_color = "white" if sum(color.rgb) < 340 else "black"
                    draw.text((x0 + 2, y0 + 2), color.id, fill=text_color)
    if show_grid:
        for x in range(project.pattern.width + 1):
            px = x * cell_size
            draw.line((px, 0, px, height), fill=(105, 120, 122, 150), width=1 if x % 8 else 2)
        for y in range(project.pattern.height + 1):
            py = y * cell_size
            draw.line((0, py, width, py), fill=(105, 120, 122, 150), width=1 if y % 8 else 2)
    return image


def export_png(project: Project, path: str | Path, *, cell_size: int = 24, show_grid: bool = True) -> None:
    render_pattern_image(project, cell_size=cell_size, show_grid=show_grid).save(path, "PNG")


def export_usage_csv(project: Project, path: str | Path) -> None:
    counts = project.pattern.usage_counts()
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["palette_index", "color_id", "name", "hex", "count"])
        for index, count in sorted(counts.items()):
            if 0 <= index < len(project.palette.colors):
                color = project.palette.colors[index]
                writer.writerow([index, color.id, color.name, color.hex, count])
        writer.writerow([])
        writer.writerow(["total_cells", sum(counts.values())])
        writer.writerow(["used_colors", len(counts)])


def export_pdf(project: Project, path: str | Path) -> None:
    writer = QPdfWriter(str(path))
    page_layout = QPageLayout(
        QPageSize(QPageSize.A4),
        QPageLayout.Landscape,
        QMarginsF(10, 10, 10, 10),
        QPageLayout.Millimeter,
    )
    writer.setPageLayout(page_layout)
    writer.setResolution(150)
    painter = QPainter(writer)
    if not painter.isActive():
        raise RuntimeError("无法创建 PDF")

    page = writer.pageLayout().paintRectPixels(writer.resolution())
    title_height = 70
    legend_width = 430
    grid_rect = QRectF(page.left(), page.top() + title_height, page.width() - legend_width, page.height() - title_height)
    cell = min(grid_rect.width() / project.pattern.width, grid_rect.height() / project.pattern.height)
    draw_w = cell * project.pattern.width
    draw_h = cell * project.pattern.height
    start_x = grid_rect.left() + (grid_rect.width() - draw_w) / 2
    start_y = grid_rect.top() + (grid_rect.height() - draw_h) / 2

    painter.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
    painter.setPen(QColor("#20252a"))
    painter.drawText(QRectF(page.left(), page.top(), page.width(), title_height), 0, project.name)

    thin = QPen(QColor(110, 122, 124), 1)
    strong = QPen(QColor(60, 74, 77), 2)
    for y in range(project.pattern.height):
        for x in range(project.pattern.width):
            idx = int(project.pattern.cells[y, x])
            rect = QRectF(start_x + x * cell, start_y + y * cell, cell, cell)
            if 0 <= idx < len(project.palette.colors):
                color = project.palette.colors[idx]
                painter.fillRect(rect, QColor(*color.rgb))
                if cell >= 18:
                    painter.setPen(QColor("white") if sum(color.rgb) < 340 else QColor("black"))
                    painter.setFont(QFont("Arial", max(5, int(cell / 5))))
                    painter.drawText(rect, 0x84, color.id)
    for x in range(project.pattern.width + 1):
        painter.setPen(strong if x % 8 == 0 else thin)
        px = start_x + x * cell
        painter.drawLine(px, start_y, px, start_y + draw_h)
    for y in range(project.pattern.height + 1):
        painter.setPen(strong if y % 8 == 0 else thin)
        py = start_y + y * cell
        painter.drawLine(start_x, py, start_x + draw_w, py)

    counts = project.pattern.usage_counts()
    lx = page.right() - legend_width + 25
    ly = page.top() + title_height
    painter.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
    painter.setPen(QColor("#20252a"))
    painter.drawText(QRectF(lx, ly, legend_width - 40, 30), 0, "材料 / 颜色统计")
    ly += 40
    painter.setFont(QFont("Microsoft YaHei", 8))
    for index, count in sorted(counts.items(), key=lambda item: -item[1]):
        if ly > page.bottom() - 25:
            break
        color = project.palette.colors[index]
        painter.fillRect(QRectF(lx, ly, 25, 25), QColor(*color.rgb))
        painter.setPen(QColor("#20252a"))
        painter.drawRect(QRectF(lx, ly, 25, 25))
        painter.drawText(QRectF(lx + 35, ly, legend_width - 70, 25), 0x84, f"{color.id}  {color.name}  × {count}")
        ly += 31
    painter.end()
