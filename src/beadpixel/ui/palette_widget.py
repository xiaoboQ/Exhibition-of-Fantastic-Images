from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QColorDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from beadpixel.models import Palette, PaletteColor


def next_user_color_id(palette: Palette) -> str:
    used = {color.id for color in palette.colors}
    index = 1
    while True:
        candidate = f"USER-{index:03d}"
        if candidate not in used:
            return candidate
        index += 1


def extract_solid_color_from_image(
    image,
    *,
    max_samples: int = 16000,
    alpha_threshold: int = 8,
    mean_limit: float = 12.0,
    p95_limit: float = 30.0,
) -> tuple[int, int, int]:
    if image is None or image.isNull():
        raise ValueError("剪贴板里没有可读取的图片。")

    width = image.width()
    height = image.height()
    step = max(1, int(math.ceil(math.sqrt((width * height) / max_samples))))
    samples: list[tuple[int, int, int]] = []
    for y in range(0, height, step):
        for x in range(0, width, step):
            color = image.pixelColor(x, y)
            if color.alpha() >= alpha_threshold:
                samples.append((color.red(), color.green(), color.blue()))

    if not samples:
        raise ValueError("图片没有足够的不透明像素。")

    values = np.asarray(samples, dtype=np.float64)
    median = np.median(values, axis=0)
    distances = np.linalg.norm(values - median, axis=1)
    mean_distance = float(np.mean(distances))
    p95_distance = float(np.percentile(distances, 95))
    if mean_distance > mean_limit or p95_distance > p95_limit:
        raise ValueError(
            "这张图片的颜色变化太大，像是复杂图片。请复制一张接近纯色的图片或色块。"
        )

    return tuple(int(round(channel)) for channel in median)  # type: ignore[return-value]


class PaletteGrid(QListWidget):
    color_selected = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setViewMode(QListWidget.IconMode)
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setWrapping(True)
        self.setWordWrap(True)
        self.setIconSize(QSize(42, 42))
        self.setGridSize(QSize(66, 70))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.itemSelectionChanged.connect(self._emit_selection)

    def set_palette(self, palette: Palette) -> None:
        selected = self.currentRow()
        self.clear()
        for index, color in enumerate(palette.colors):
            pixmap = QPixmap(42, 42)
            pixmap.fill(QColor(*color.rgb))
            painter = QPainter(pixmap)
            border = QColor("#e8eceb") if sum(color.rgb) < 280 else QColor("#252a30")
            painter.setPen(QPen(border, 1))
            painter.drawRect(0, 0, 41, 41)
            if not color.enabled:
                painter.setPen(QPen(QColor("#ff6b6b"), 3))
                painter.drawLine(5, 37, 37, 5)
            painter.end()

            item = QListWidgetItem(QIcon(pixmap), color.id)
            item.setData(Qt.UserRole, index)
            state = "启用" if color.enabled else "禁用"
            item.setToolTip(f"{color.name}\n{color.id}\n{color.hex}\n{state}")
            if not color.enabled:
                item.setForeground(QColor("#86929d"))
            self.addItem(item)
        if self.count():
            self.setCurrentRow(max(0, min(selected, self.count() - 1)))

    def _emit_selection(self) -> None:
        item = self.currentItem()
        if item is not None:
            self.color_selected.emit(int(item.data(Qt.UserRole)))


class PalettePanel(QWidget):
    color_selected = Signal(int)
    palette_changed = Signal()
    new_palette_requested = Signal()
    delete_color_requested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette: Palette | None = None
        self.grid = PaletteGrid()
        self.palette_info = QLabel()
        self.palette_info.setWordWrap(True)
        self.info = QLabel("未选择颜色")
        self.info.setObjectName("detailLabel")
        self.info.setWordWrap(True)

        self.new_palette_button = QPushButton("新建空白色盘")
        self.rename_palette_button = QPushButton("重命名色盘")
        self.add_button = QPushButton("添加颜色")
        self.paste_button = QPushButton("从剪贴板纯色图添加")
        self.edit_color_button = QPushButton("修改颜色")
        self.edit_name_button = QPushButton("编辑名称")
        self.toggle_button = QPushButton("启用/禁用")
        self.delete_button = QPushButton("删除颜色")
        self.delete_button.setObjectName("dangerButton")

        palette_group = QGroupBox("色盘")
        palette_layout = QVBoxLayout(palette_group)
        palette_layout.addWidget(self.palette_info)
        palette_buttons = QHBoxLayout()
        palette_buttons.addWidget(self.new_palette_button)
        palette_buttons.addWidget(self.rename_palette_button)
        palette_layout.addLayout(palette_buttons)

        color_group = QGroupBox("颜色")
        color_layout = QGridLayout(color_group)
        for position, button in enumerate(
            (
                self.add_button,
                self.paste_button,
                self.edit_color_button,
                self.edit_name_button,
                self.toggle_button,
                self.delete_button,
            )
        ):
            color_layout.addWidget(button, position // 2, position % 2)

        layout = QVBoxLayout(self)
        layout.addWidget(palette_group)
        layout.addWidget(self.grid, 1)
        layout.addWidget(self.info)
        layout.addWidget(color_group)

        self.grid.color_selected.connect(self._selection_changed)
        self.grid.color_selected.connect(self.color_selected)
        self.new_palette_button.clicked.connect(self.new_palette_requested)
        self.rename_palette_button.clicked.connect(self._rename_palette)
        self.add_button.clicked.connect(self._add_color)
        self.paste_button.clicked.connect(self._add_color_from_clipboard)
        self.edit_color_button.clicked.connect(self._edit_color)
        self.edit_name_button.clicked.connect(self._edit_name)
        self.toggle_button.clicked.connect(self._toggle_color)
        self.delete_button.clicked.connect(self._delete_color)
        self._update_action_state()

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.grid.set_palette(palette)
        self._refresh_palette_info()
        self._selection_changed(self.grid.currentRow())

    def current_index(self) -> int:
        return self.grid.currentRow()

    def _refresh_palette_info(self) -> None:
        if self._palette is None:
            self.palette_info.setText("未加载色盘")
            return
        enabled = sum(1 for color in self._palette.colors if color.enabled)
        total = len(self._palette.colors)
        self.palette_info.setText(f"{self._palette.name}\n{enabled}/{total} 个颜色启用")

    def _selection_changed(self, index: int) -> None:
        if self._palette is None or not (0 <= index < len(self._palette.colors)):
            self.info.setText("未选择颜色")
            self._update_action_state()
            return
        color = self._palette.colors[index]
        state = "启用" if color.enabled else "禁用"
        self.info.setText(f"{color.name}\n{color.id}  {color.hex}  {state}")
        self._update_action_state()

    def _update_action_state(self) -> None:
        has_palette = self._palette is not None
        has_color = has_palette and 0 <= self.grid.currentRow() < len(self._palette.colors)
        for button in (
            self.rename_palette_button,
            self.add_button,
            self.paste_button,
        ):
            button.setEnabled(has_palette)
        for button in (
            self.edit_color_button,
            self.edit_name_button,
            self.toggle_button,
            self.delete_button,
        ):
            button.setEnabled(bool(has_color))

    def _append_color(
        self,
        rgb: tuple[int, int, int],
        *,
        source_type: str = "MANUAL",
        metadata: dict | None = None,
    ) -> None:
        if self._palette is None:
            return
        color_id = next_user_color_id(self._palette)
        color = PaletteColor(
            id=color_id,
            name=f"自定义颜色 {color_id[-3:]}",
            rgb=rgb,
            source_type=source_type,
            metadata=metadata or {},
        )
        self._palette.colors.append(color)
        self.grid.set_palette(self._palette)
        self.grid.setCurrentRow(len(self._palette.colors) - 1)
        self._refresh_palette_info()
        self.palette_changed.emit()

    def _add_color(self) -> None:
        if self._palette is None:
            return
        qcolor = QColorDialog.getColor(parent=self, title="选择颜色")
        if not qcolor.isValid():
            return
        self._append_color((qcolor.red(), qcolor.green(), qcolor.blue()))

    def _add_color_from_clipboard(self) -> None:
        image = QApplication.clipboard().image()
        try:
            rgb = extract_solid_color_from_image(image)
        except ValueError as exc:
            QMessageBox.warning(self, "无法从图片新增颜色", str(exc))
            return
        self._append_color(rgb, source_type="CLIPBOARD_IMAGE", metadata={"method": "solid-image-median"})

    def _edit_color(self) -> None:
        if self._palette is None:
            return
        index = self.grid.currentRow()
        if not (0 <= index < len(self._palette.colors)):
            return
        color = self._palette.colors[index]
        qcolor = QColorDialog.getColor(QColor(*color.rgb), self, "修改颜色")
        if not qcolor.isValid():
            return
        color.rgb = (qcolor.red(), qcolor.green(), qcolor.blue())
        color.source_type = "MANUAL"
        self.grid.set_palette(self._palette)
        self.grid.setCurrentRow(index)
        self._selection_changed(index)
        self.palette_changed.emit()

    def _edit_name(self) -> None:
        if self._palette is None:
            return
        index = self.grid.currentRow()
        if index < 0:
            return
        color = self._palette.colors[index]
        text, ok = QInputDialog.getText(self, "编辑名称", "颜色名称：", text=color.name)
        if ok and text.strip():
            color.name = text.strip()
            self.grid.set_palette(self._palette)
            self.grid.setCurrentRow(index)
            self._selection_changed(index)
            self.palette_changed.emit()

    def _rename_palette(self) -> None:
        if self._palette is None:
            return
        text, ok = QInputDialog.getText(self, "重命名色盘", "色盘名称：", text=self._palette.name)
        if ok and text.strip():
            self._palette.name = text.strip()
            self._refresh_palette_info()
            self.palette_changed.emit()

    def _toggle_color(self) -> None:
        if self._palette is None:
            return
        index = self.grid.currentRow()
        if index < 0:
            return
        color = self._palette.colors[index]
        enabled_count = sum(1 for item in self._palette.colors if item.enabled)
        if color.enabled and enabled_count <= 1:
            QMessageBox.warning(self, "无法禁用", "色盘至少需要保留一个启用颜色；如果想重新开始，请使用“新建空白色盘”。")
            return
        color.enabled = not color.enabled
        self.grid.set_palette(self._palette)
        self.grid.setCurrentRow(index)
        self._refresh_palette_info()
        self._selection_changed(index)
        self.palette_changed.emit()

    def _delete_color(self) -> None:
        index = self.grid.currentRow()
        if index >= 0:
            self.delete_color_requested.emit(index)
