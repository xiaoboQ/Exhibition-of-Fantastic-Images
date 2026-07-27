from __future__ import annotations

import io
from uuid import uuid4

from PIL import Image
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from beadpixel.algorithms.image_convert import ConversionOptions
from beadpixel.algorithms.palette_extract import (
    ExtractedColor,
    extract_grid_palette,
    extract_palette_kmeans,
    make_palette,
)
from beadpixel.models import Palette


def qimage_to_pil(image: QImage) -> Image.Image:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise ValueError("无法把截图转换为 PNG 数据")
    buffer.close()
    return Image.open(io.BytesIO(bytes(data))).convert("RGBA")


class ConversionDialog(QDialog):
    def __init__(self, width: int, height: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("图片转像素画")
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 512)
        self.width_spin.setValue(width)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(1, 512)
        self.height_spin.setValue(height)
        self.sampling = QComboBox()
        self.sampling.addItem("区域平均（照片）", "box")
        self.sampling.addItem("最近邻（已有像素画）", "nearest")
        self.sampling.addItem("区域主色（插画）", "dominant")
        self.crop_mode = QComboBox()
        self.crop_mode.addItem("覆盖画布并居中裁剪", "cover")
        self.crop_mode.addItem("完整保留并透明留边", "contain")
        self.dither = QCheckBox("Floyd–Steinberg 抖动")
        self.cleanup = QCheckBox("清理孤立像素")
        self.cleanup.setChecked(True)

        form = QFormLayout()
        form.addRow("画布宽度", self.width_spin)
        form.addRow("画布高度", self.height_spin)
        form.addRow("采样方式", self.sampling)
        form.addRow("图片适配", self.crop_mode)
        form.addRow("", self.dither)
        form.addRow("", self.cleanup)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def values(self) -> tuple[int, int, ConversionOptions]:
        options = ConversionOptions(
            sampling=str(self.sampling.currentData()),
            dither=self.dither.isChecked(),
            cleanup_isolated=self.cleanup.isChecked(),
            crop_mode=str(self.crop_mode.currentData()),
        )
        return self.width_spin.value(), self.height_spin.value(), options


class KMeansPaletteDialog(QDialog):
    def __init__(self, image: Image.Image, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("K-Means 从图片反推色盘")
        self.image = image
        self.result: Palette | None = None
        self.name_edit = QLineEdit("图片提取色盘")
        self.count_spin = QSpinBox()
        self.count_spin.setRange(2, 128)
        self.count_spin.setValue(24)
        self.preview = QListWidget()
        self.preview.setViewMode(QListWidget.IconMode)
        self.preview.setIconSize(QPixmap(42, 42).size())
        self.extract_button = QPushButton("执行 K-Means")
        self.extract_button.clicked.connect(self._extract)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept_result)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow("色盘名称", self.name_edit)
        form.addRow("颜色数量 K", self.count_spin)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.extract_button)
        layout.addWidget(self.preview, 1)
        layout.addWidget(buttons)
        self.resize(620, 520)

    def _extract(self) -> None:
        try:
            colors = extract_palette_kmeans(self.image, self.count_spin.value())
            self.result = make_palette(
                colors,
                name=self.name_edit.text().strip() or "图片提取色盘",
                palette_id=f"kmeans:{uuid4()}",
                source_type="IMAGE",
                code_prefix="IMG",
                metadata={"method": "opencv-kmeans", "requestedK": self.count_spin.value()},
            )
            self._show_colors(colors)
        except Exception as exc:
            QMessageBox.critical(self, "提取失败", str(exc))

    def _show_colors(self, colors: list[ExtractedColor]) -> None:
        from PySide6.QtGui import QIcon
        self.preview.clear()
        for index, color in enumerate(colors, start=1):
            pixmap = QPixmap(42, 42)
            pixmap.fill(QColor(*color.rgb))
            item = QListWidgetItem(QIcon(pixmap), f"IMG-{index:03d}\n#{color.rgb[0]:02X}{color.rgb[1]:02X}{color.rgb[2]:02X}")
            self.preview.addItem(item)

    def _accept_result(self) -> None:
        if self.result is None:
            self._extract()
        if self.result is not None:
            self.result.name = self.name_edit.text().strip() or self.result.name
            self.accept()


class CropPreview(QWidget):
    def __init__(self, image: QImage, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.image = image
        self.start: QPoint | None = None
        self.end: QPoint | None = None
        self.setMinimumSize(640, 360)
        self.setMouseTracking(True)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#15191d"))
        target = self._target_rect()
        painter.drawImage(target, self.image)
        rect = self.selection_widget_rect()
        if rect is not None:
            painter.setPen(QPen(QColor("#19c9c3"), 3, Qt.DashLine))
            painter.drawRect(rect)

    def _target_rect(self) -> QRect:
        scaled = self.image.size().scaled(self.size(), Qt.KeepAspectRatio)
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        return QRect(x, y, scaled.width(), scaled.height())

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self.start = event.position().toPoint()
            self.end = self.start
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.start is not None:
            self.end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and self.start is not None:
            self.end = event.position().toPoint()
            self.update()

    def selection_widget_rect(self) -> QRect | None:
        if self.start is None or self.end is None:
            return None
        rect = QRect(self.start, self.end).normalized().intersected(self._target_rect())
        return rect if rect.width() > 4 and rect.height() > 4 else None

    def image_crop(self) -> tuple[int, int, int, int] | None:
        selection = self.selection_widget_rect()
        if selection is None:
            return None
        target = self._target_rect()
        sx = self.image.width() / target.width()
        sy = self.image.height() / target.height()
        left = round((selection.left() - target.left()) * sx)
        top = round((selection.top() - target.top()) * sy)
        right = round((selection.right() - target.left() + 1) * sx)
        bottom = round((selection.bottom() - target.top() + 1) * sy)
        return (
            max(0, left),
            max(0, top),
            min(self.image.width(), right),
            min(self.image.height(), bottom),
        )


class GridPaletteDialog(QDialog):
    def __init__(self, image: QImage, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("从截图网格提取色盘")
        self.qimage = image
        self.pil_image = qimage_to_pil(image)
        self.result: Palette | None = None
        self.preview_widget = CropPreview(image)
        self.rows = QSpinBox(); self.rows.setRange(1, 64); self.rows.setValue(6)
        self.columns = QSpinBox(); self.columns.setRange(1, 32); self.columns.setValue(4)
        self.sample_percent = QSpinBox(); self.sample_percent.setRange(20, 100); self.sample_percent.setValue(58)
        self.deduplicate = QCheckBox("去除完全重复颜色")
        self.name_edit = QLineEdit("截图提取色盘")
        self.extract_button = QPushButton("按框选区域提取")
        self.extract_button.clicked.connect(self._extract)
        self.result_label = QLabel("拖动鼠标框选色盘区域；未框选时使用整张图。")
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept_result)
        buttons.rejected.connect(self.reject)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("行")); controls.addWidget(self.rows)
        controls.addWidget(QLabel("列")); controls.addWidget(self.columns)
        controls.addWidget(QLabel("中心采样 %")); controls.addWidget(self.sample_percent)
        controls.addWidget(self.deduplicate)
        layout = QVBoxLayout(self)
        layout.addWidget(self.preview_widget, 1)
        layout.addLayout(controls)
        layout.addWidget(self.name_edit)
        layout.addWidget(self.extract_button)
        layout.addWidget(self.result_label)
        layout.addWidget(buttons)
        self.resize(820, 620)

    def _extract(self) -> None:
        try:
            crop = self.preview_widget.image_crop()
            colors = extract_grid_palette(
                self.pil_image,
                self.rows.value(),
                self.columns.value(),
                crop=crop,
                sample_ratio=self.sample_percent.value() / 100,
                deduplicate=self.deduplicate.isChecked(),
            )
            self.result = make_palette(
                colors,
                name=self.name_edit.text().strip() or "截图提取色盘",
                palette_id=f"screenshot:{uuid4()}",
                source_type="SCREENSHOT",
                code_prefix="EVT",
                metadata={
                    "rows": self.rows.value(),
                    "columns": self.columns.value(),
                    "crop": crop,
                    "sampleRatio": self.sample_percent.value() / 100,
                    "officialStatus": "unknown",
                },
            )
            self.result_label.setText(f"已提取 {len(colors)} 个颜色。官方色号仍标记为未知。")
        except Exception as exc:
            QMessageBox.critical(self, "提取失败", str(exc))

    def _accept_result(self) -> None:
        if self.result is None:
            self._extract()
        if self.result is not None:
            self.result.name = self.name_edit.text().strip() or self.result.name
            self.accept()
