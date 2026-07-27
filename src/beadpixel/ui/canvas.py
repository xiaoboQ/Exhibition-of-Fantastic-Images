from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QMouseEvent,
    QPainter,
    QPen,
    QUndoCommand,
    QUndoStack,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from beadpixel.constants import EMPTY_CELL
from beadpixel.models import Palette, Pattern


@dataclass(frozen=True, slots=True)
class CellChange:
    x: int
    y: int
    old: int
    new: int


class CellEditCommand(QUndoCommand):
    def __init__(
        self,
        canvas: "PixelCanvas",
        changes: list[CellChange],
        label: str,
        *,
        already_applied: bool = False,
    ) -> None:
        super().__init__(label)
        self.canvas = canvas
        self.changes = changes
        self._skip_first_redo = already_applied

    def undo(self) -> None:
        for change in self.changes:
            self.canvas.pattern.cells[change.y, change.x] = change.old
        self.canvas._notify_pattern_changed()

    def redo(self) -> None:
        if self._skip_first_redo:
            self._skip_first_redo = False
            return
        for change in self.changes:
            self.canvas.pattern.cells[change.y, change.x] = change.new
        self.canvas._notify_pattern_changed()


class PixelCanvas(QWidget):
    pattern_changed = Signal()
    color_picked = Signal(int)
    cursor_changed = Signal(int, int)
    zoom_changed = Signal(int)
    pan_requested = Signal(int, int)
    reference_transform_changed = Signal()

    def __init__(self, undo_stack: QUndoStack, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.pattern = Pattern.blank()
        self.palette: Palette | None = None
        self.source_image: QImage | None = None
        self.reference_opacity = 0.35
        self.reference_offset = QPointF(0, 0)
        self.reference_scale = 1.0
        self.cell_size = 24
        self.grid_visible = True
        self.tool = "pan"
        self.current_color = 0
        self.undo_stack = undo_stack
        self._stroke_changes: dict[tuple[int, int], CellChange] = {}
        self._mouse_down = False
        self._dragging_reference = False
        self._dragging_pan = False
        self._pan_last: QPoint | None = None
        self.setMouseTracking(True)
        self.setCursor(Qt.OpenHandCursor)
        self.setMinimumSize(self.pattern.width * self.cell_size, self.pattern.height * self.cell_size)

    def set_document(self, pattern: Pattern, palette: Palette, source_image: QImage | None) -> None:
        self.pattern = pattern
        self.palette = palette
        self.source_image = source_image
        self._update_size()
        self.update()

    def reset_reference_transform(self) -> None:
        if self.source_image is None or self.source_image.isNull():
            self.reference_offset = QPointF(0, 0)
            self.reference_scale = 1.0
            return
        scale_x = self.pattern.width / max(1, self.source_image.width())
        scale_y = self.pattern.height / max(1, self.source_image.height())
        self.reference_scale = min(scale_x, scale_y)
        display_w = self.source_image.width() * self.reference_scale
        display_h = self.source_image.height() * self.reference_scale
        self.reference_offset = QPointF(
            (self.pattern.width - display_w) / 2,
            (self.pattern.height - display_h) / 2,
        )
        self.reference_transform_changed.emit()
        self.update()

    def reference_transform(self) -> dict[str, object]:
        return {
            "offset": [float(self.reference_offset.x()), float(self.reference_offset.y())],
            "scale": float(self.reference_scale),
        }

    def set_reference_transform(self, data: dict | None) -> None:
        if not data:
            self.reset_reference_transform()
            return
        try:
            offset = data.get("offset", [0, 0])
            self.reference_offset = QPointF(float(offset[0]), float(offset[1]))
            self.reference_scale = max(0.0001, float(data.get("scale", 1.0)))
        except Exception:
            self.reset_reference_transform()
            return
        self.update()

    def set_zoom(self, cell_size: int) -> None:
        next_size = max(8, min(96, cell_size))
        if next_size == self.cell_size:
            return
        self.cell_size = next_size
        self._update_size()
        self.zoom_changed.emit(self.cell_size)

    def _update_size(self) -> None:
        self.setFixedSize(self.pattern.width * self.cell_size, self.pattern.height * self.cell_size)
        self.updateGeometry()
        self.update()

    def update_cursor(self) -> None:
        if self.tool == "pan":
            self.setCursor(Qt.OpenHandCursor)
        elif self.tool == "reference":
            self.setCursor(Qt.SizeAllCursor)
        elif self.tool == "eyedropper":
            self.setCursor(Qt.CrossCursor)
        else:
            self.setCursor(Qt.ArrowCursor)

    def _can_use_current_color(self) -> bool:
        return (
            self.palette is not None
            and 0 <= self.current_color < len(self.palette.colors)
            and self.palette.colors[self.current_color].enabled
        )

    def _reference_rect(self) -> QRectF | None:
        if self.source_image is None or self.source_image.isNull():
            return None
        return QRectF(
            self.reference_offset.x() * self.cell_size,
            self.reference_offset.y() * self.cell_size,
            self.source_image.width() * self.reference_scale * self.cell_size,
            self.source_image.height() * self.reference_scale * self.cell_size,
        )

    def render_reference_view(
        self,
        output_width: int | None = None,
        output_height: int | None = None,
        *,
        oversample: int = 8,
    ) -> QImage | None:
        if self.source_image is None or self.source_image.isNull():
            return None
        if output_width is None:
            output_width = self.pattern.width
        if output_height is None:
            output_height = self.pattern.height
        render_width = max(1, int(output_width) * max(1, oversample))
        render_height = max(1, int(output_height) * max(1, oversample))
        scale_x = render_width / self.pattern.width
        scale_y = render_height / self.pattern.height
        rect = QRectF(
            self.reference_offset.x() * scale_x,
            self.reference_offset.y() * scale_y,
            self.source_image.width() * self.reference_scale * scale_x,
            self.source_image.height() * self.reference_scale * scale_y,
        )
        image = QImage(render_width, render_height, QImage.Format_RGBA8888)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.drawImage(rect, self.source_image)
        painter.end()
        return image

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#fbfaf4"))

        reference_rect = self._reference_rect()
        if reference_rect is not None and self.reference_opacity > 0:
            painter.save()
            painter.setOpacity(self.reference_opacity)
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            painter.drawImage(reference_rect, self.source_image)
            painter.restore()

        if self.palette is not None:
            for y in range(self.pattern.height):
                for x in range(self.pattern.width):
                    index = int(self.pattern.cells[y, x])
                    if 0 <= index < len(self.palette.colors):
                        palette_color = self.palette.colors[index]
                        color = QColor(*palette_color.rgb)
                        rect = QRect(x * self.cell_size, y * self.cell_size, self.cell_size, self.cell_size)
                        painter.fillRect(
                            rect,
                            color,
                        )
                        if self.cell_size >= 30:
                            self._draw_cell_label(painter, rect, palette_color.id, palette_color.rgb)

        if self.grid_visible:
            thin = QPen(QColor(128, 142, 144, 120), 1)
            strong = QPen(QColor(74, 91, 94, 170), 2)
            for x in range(self.pattern.width + 1):
                painter.setPen(strong if x % 8 == 0 else thin)
                px = x * self.cell_size
                painter.drawLine(px, 0, px, self.height())
            for y in range(self.pattern.height + 1):
                painter.setPen(strong if y % 8 == 0 else thin)
                py = y * self.cell_size
                painter.drawLine(0, py, self.width(), py)

    def _draw_cell_label(
        self,
        painter: QPainter,
        rect: QRect,
        label: str,
        rgb: tuple[int, int, int],
    ) -> None:
        text = str(label)
        font_size = max(7, min(16, int(self.cell_size * 0.32)))
        font = QFont("Arial", font_size, QFont.Bold)
        metrics = QFontMetrics(font)
        while font_size > 6 and metrics.horizontalAdvance(text) > rect.width() - 4:
            font_size -= 1
            font.setPointSize(font_size)
            metrics = QFontMetrics(font)

        r, g, b = (channel / 255 for channel in rgb)
        r = r / 12.92 if r <= 0.04045 else ((r + 0.055) / 1.055) ** 2.4
        g = g / 12.92 if g <= 0.04045 else ((g + 0.055) / 1.055) ** 2.4
        b = b / 12.92 if b <= 0.04045 else ((b + 0.055) / 1.055) ** 2.4
        luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b

        painter.save()
        painter.setFont(font)
        painter.setPen(QColor("#ffffff") if luminance < 0.42 else QColor("#111111"))
        painter.drawText(rect.adjusted(2, 1, -2, -1), Qt.AlignCenter, text)
        painter.restore()

    def _cell_at(self, position: QPoint) -> tuple[int, int] | None:
        x = position.x() // self.cell_size
        y = position.y() // self.cell_size
        if 0 <= x < self.pattern.width and 0 <= y < self.pattern.height:
            return x, y
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MiddleButton:
            self._pan_last = event.globalPosition().toPoint()
            return
        if event.button() != Qt.LeftButton:
            return
        if self.tool == "pan":
            self._dragging_pan = True
            self._pan_last = event.globalPosition().toPoint()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        if self.tool == "reference" and self.source_image is not None and not self.source_image.isNull():
            self._dragging_reference = True
            self._pan_last = event.globalPosition().toPoint()
            event.accept()
            return
        if self.tool == "reference":
            event.accept()
            return
        cell = self._cell_at(event.position().toPoint())
        if cell is None:
            return
        self._mouse_down = True
        self._stroke_changes.clear()
        x, y = cell
        if self.tool == "fill":
            if not self._can_use_current_color():
                self._mouse_down = False
                return
            self._fill(x, y, self.current_color)
            self._mouse_down = False
        elif self.tool == "eyedropper":
            value = int(self.pattern.cells[y, x])
            if value >= 0:
                self.color_picked.emit(value)
            self._mouse_down = False
        elif self.tool in {"pen", "eraser"}:
            if self.tool == "pen" and not self._can_use_current_color():
                self._mouse_down = False
                return
            new_value = self.current_color if self.tool == "pen" else EMPTY_CELL
            self._stroke_cell(x, y, new_value)
        else:
            self._mouse_down = False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging_pan and self._pan_last is not None:
            current = event.globalPosition().toPoint()
            delta = current - self._pan_last
            self._pan_last = current
            self.pan_requested.emit(delta.x(), delta.y())
            event.accept()
            return
        if self._dragging_reference and self._pan_last is not None:
            current = event.globalPosition().toPoint()
            delta = current - self._pan_last
            self._pan_last = current
            self.reference_offset += QPointF(delta.x() / self.cell_size, delta.y() / self.cell_size)
            self.reference_transform_changed.emit()
            self.update()
            event.accept()
            return
        cell = self._cell_at(event.position().toPoint())
        if cell is not None:
            self.cursor_changed.emit(*cell)
        if self._mouse_down and self.tool in {"pen", "eraser"} and cell is not None:
            if self.tool == "pen" and not self._can_use_current_color():
                return
            new_value = self.current_color if self.tool == "pen" else EMPTY_CELL
            self._stroke_cell(*cell, new_value)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MiddleButton:
            self._pan_last = None
            return
        if event.button() == Qt.LeftButton and self._dragging_pan:
            self._dragging_pan = False
            self._pan_last = None
            self.update_cursor()
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._dragging_reference:
            self._dragging_reference = False
            self._pan_last = None
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._mouse_down:
            self._mouse_down = False
            changes = list(self._stroke_changes.values())
            if changes:
                self.undo_stack.push(
                    CellEditCommand(self, changes, "绘制像素", already_applied=True)
                )
            self._stroke_changes.clear()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                if self.tool == "reference" and self.source_image is not None and not self.source_image.isNull():
                    self._zoom_reference(1.08 if delta > 0 else 1 / 1.08, event.position())
                else:
                    step = 4 if delta > 0 else -4
                    self.set_zoom(self.cell_size + step)
                event.accept()
                return
        super().wheelEvent(event)

    def _zoom_reference(self, factor: float, position) -> None:
        old_scale = self.reference_scale
        new_scale = max(0.0001, min(100.0, old_scale * factor))
        if new_scale == old_scale:
            return
        anchor = QPointF(position.x() / self.cell_size, position.y() / self.cell_size)
        image_point = (anchor - self.reference_offset) / old_scale
        self.reference_scale = new_scale
        self.reference_offset = anchor - image_point * new_scale
        self.reference_transform_changed.emit()
        self.update()

    def _stroke_cell(self, x: int, y: int, new_value: int) -> None:
        old_current = int(self.pattern.cells[y, x])
        key = (x, y)
        if key not in self._stroke_changes:
            if old_current == new_value:
                return
            self._stroke_changes[key] = CellChange(x, y, old_current, new_value)
        else:
            initial = self._stroke_changes[key].old
            self._stroke_changes[key] = CellChange(x, y, initial, new_value)
        self.pattern.cells[y, x] = new_value
        self._notify_pattern_changed()

    def _fill(self, x: int, y: int, new_value: int) -> None:
        old_value = int(self.pattern.cells[y, x])
        if old_value == new_value:
            return
        queue = deque([(x, y)])
        visited = {(x, y)}
        changes: list[CellChange] = []
        while queue:
            cx, cy = queue.popleft()
            if int(self.pattern.cells[cy, cx]) != old_value:
                continue
            changes.append(CellChange(cx, cy, old_value, new_value))
            self.pattern.cells[cy, cx] = new_value
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < self.pattern.width and 0 <= ny < self.pattern.height and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    if int(self.pattern.cells[ny, nx]) == old_value:
                        queue.append((nx, ny))
        if changes:
            self.undo_stack.push(CellEditCommand(self, changes, "区域填充", already_applied=True))
            self._notify_pattern_changed()

    def replace_pattern(self, new_pattern: Pattern, label: str = "替换图案") -> None:
        old = self.pattern.cells.copy()
        if old.shape != new_pattern.cells.shape:
            self.pattern = new_pattern
            self._update_size()
            self._notify_pattern_changed()
            self.undo_stack.clear()
            return
        changes: list[CellChange] = []
        ys, xs = np.where(old != new_pattern.cells)
        for y, x in zip(ys, xs, strict=True):
            changes.append(CellChange(int(x), int(y), int(old[y, x]), int(new_pattern.cells[y, x])))
        self.pattern.cells[:, :] = new_pattern.cells
        if changes:
            self.undo_stack.push(CellEditCommand(self, changes, label, already_applied=True))
        self._notify_pattern_changed()

    def _notify_pattern_changed(self) -> None:
        self.update()
        self.pattern_changed.emit()
