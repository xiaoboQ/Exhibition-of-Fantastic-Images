from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from beadpixel.models import Palette, Pattern


class NavigatorPanel(QWidget):
    zoom_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.preview = QLabel("导航器")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(170, 170)
        self.preview.setMaximumHeight(210)
        self.preview.setStyleSheet("background:#11161c;border:1px solid #303946;border-radius:6px;")
        self.zoom_label = QLabel("缩放：24 px/格")
        self.zoom_hint = QLabel("Ctrl + 鼠标滚轮缩放")
        self.zoom_hint.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.preview)
        layout.addWidget(self.zoom_label)
        layout.addWidget(self.zoom_hint)

    def _zoom_changed(self, value: int) -> None:
        self.zoom_label.setText(f"缩放：{value} px/格")
        self.zoom_changed.emit(value)

    def set_zoom_value(self, value: int) -> None:
        self.zoom_label.setText(f"缩放：{value} px/格")

    def set_preview(self, pattern: Pattern, palette: Palette) -> None:
        image = QImage(pattern.width, pattern.height, QImage.Format_RGBA8888)
        image.fill(QColor(245, 243, 236, 255))
        painter = QPainter(image)
        for y in range(pattern.height):
            for x in range(pattern.width):
                index = int(pattern.cells[y, x])
                if 0 <= index < len(palette.colors):
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(*palette.colors[index].rgb))
                    painter.drawRect(x, y, 1, 1)
        painter.end()
        target_size = QSize(max(32, self.preview.width() - 12), max(32, self.preview.height() - 12))
        pixmap = QPixmap.fromImage(image).scaled(
            target_size,
            Qt.KeepAspectRatio,
            Qt.FastTransformation,
        )
        self.preview.setPixmap(pixmap)
