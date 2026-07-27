from __future__ import annotations

import io
from importlib.resources import files
from pathlib import Path
from uuid import uuid4

from PIL import Image
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt
from PySide6.QtGui import QAction, QBrush, QCloseEvent, QColor, QIcon, QImage, QKeySequence, QUndoStack
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from beadpixel.algorithms.image_convert import convert_image_to_pattern, normalize_to_srgb
from beadpixel.builtin_palettes import load_mard_palette
from beadpixel.constants import APP_NAME, APP_VERSION, EMPTY_CELL, PROJECT_EXTENSION
from beadpixel.exporters import export_pdf, export_png, export_usage_csv
from beadpixel.models import Palette, Pattern, Project
from beadpixel.palette_io import (
    load_palette_csv,
    load_palette_json,
    save_palette_csv,
    save_palette_json,
)
from beadpixel.project_io import load_project, save_project
from beadpixel.ui.canvas import PixelCanvas
from beadpixel.ui.dialogs import ConversionDialog, GridPaletteDialog, KMeansPaletteDialog, qimage_to_pil
from beadpixel.ui.navigator import NavigatorPanel
from beadpixel.ui.palette_widget import PalettePanel


def load_builtin_palette(filename: str = "basic_32.json") -> Palette:
    path = files("beadpixel.resources").joinpath("palettes").joinpath(filename)
    import json
    return Palette.from_dict(json.loads(path.read_text(encoding="utf-8")))


def pil_to_png_bytes(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def png_bytes_to_qimage(data: bytes | None) -> QImage | None:
    if not data:
        return None
    image = QImage()
    image.loadFromData(QByteArray(data), "PNG")
    return image


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        icon_path = files("beadpixel.resources").joinpath("icons").joinpath("app.png")
        self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1480, 900)
        self.project_path: Path | None = None
        self.dirty = False
        self.undo_stack = QUndoStack(self)
        self.project = Project("未命名项目", load_mard_palette(), Pattern.blank())
        self._build_actions()
        self._build_ui()
        self._bind_project(self.project)
        self._set_dirty(False)

    def _build_actions(self) -> None:
        self.action_new = QAction("新建", self, shortcut=QKeySequence.New, triggered=self.new_project)
        self.action_open_project = QAction("打开项目", self, shortcut=QKeySequence.Open, triggered=self.open_project)
        self.action_save = QAction("保存", self, shortcut=QKeySequence.Save, triggered=self.save)
        self.action_save_as = QAction("另存为", self, shortcut=QKeySequence.SaveAs, triggered=self.save_as)
        self.action_import_image = QAction("导入参考图片", self, shortcut="Ctrl+I", triggered=self.import_image)
        self.action_convert = QAction("生成像素画", self, shortcut="Ctrl+G", triggered=self.convert_source_image)
        self.action_export_png = QAction("导出 PNG", self, triggered=self.export_png_action)
        self.action_export_pdf = QAction("导出 PDF", self, triggered=self.export_pdf_action)
        self.action_export_csv = QAction("导出用量 CSV", self, triggered=self.export_csv_action)
        self.action_import_palette = QAction("导入色盘", self, triggered=self.import_palette)
        self.action_export_palette = QAction("导出色盘", self, triggered=self.export_palette)
        self.action_new_palette = QAction("新建空白色盘", self, triggered=self.new_blank_palette)
        self.action_kmeans = QAction("K-Means 从参考图提取", self, triggered=self.kmeans_from_source)
        self.action_grid_file = QAction("从截图文件提取色盘", self, triggered=self.grid_palette_from_file)
        self.action_grid_clipboard = QAction("从剪贴板提取色盘", self, shortcut="Ctrl+Shift+V", triggered=self.grid_palette_from_clipboard)
        self.action_resize = QAction("调整画布大小", self, triggered=self.resize_board)
        self.action_undo = self.undo_stack.createUndoAction(self, "撤销")
        self.action_undo.setShortcut(QKeySequence.Undo)
        self.action_redo = self.undo_stack.createRedoAction(self, "重做")
        self.action_redo.setShortcut(QKeySequence.Redo)
        self.action_about = QAction("关于", self, triggered=self.show_about)

    def _build_ui(self) -> None:
        file_menu = self.menuBar().addMenu("文件")
        for action in (self.action_new, self.action_open_project, self.action_save, self.action_save_as):
            file_menu.addAction(action)
        file_menu.addSeparator()
        file_menu.addAction(self.action_import_image)
        file_menu.addAction(self.action_convert)
        file_menu.addSeparator()
        file_menu.addAction(self.action_export_png)
        file_menu.addAction(self.action_export_pdf)
        file_menu.addAction(self.action_export_csv)
        file_menu.addSeparator()
        file_menu.addAction("退出", self.close)

        edit_menu = self.menuBar().addMenu("编辑")
        edit_menu.addAction(self.action_undo)
        edit_menu.addAction(self.action_redo)
        edit_menu.addAction(self.action_resize)

        palette_menu = self.menuBar().addMenu("色盘")
        palette_menu.addAction(self.action_new_palette)
        palette_menu.addSeparator()
        builtin_menu = palette_menu.addMenu("内置色盘")
        builtin_menu.addAction("MARD 拼豆 291 色", lambda: self._replace_palette(load_mard_palette()))
        builtin_menu.addAction("基础 32 色", lambda: self._replace_palette(load_builtin_palette("basic_32.json")))
        palette_menu.addSeparator()
        palette_menu.addAction(self.action_import_palette)
        palette_menu.addAction(self.action_export_palette)
        palette_menu.addSeparator()
        palette_menu.addAction(self.action_kmeans)
        palette_menu.addAction(self.action_grid_file)
        palette_menu.addAction(self.action_grid_clipboard)

        help_menu = self.menuBar().addMenu("帮助")
        help_menu.addAction(self.action_about)

        self.navigator = NavigatorPanel()
        left_panel = self._build_left_sidebar()

        self.canvas = PixelCanvas(self.undo_stack)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.canvas)
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignCenter)

        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(330)
        self.tabs.setMaximumWidth(420)
        self.palette_panel = PalettePanel()
        self.tabs.addTab(self._build_tools_tab(), "工具")
        self.tabs.addTab(self.palette_panel, "色盘")
        self.tabs.addTab(self._build_convert_tab(), "转换")
        self.tabs.addTab(self._build_stats_tab(), "统计")

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_panel)
        splitter.addWidget(self.scroll)
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([210, 900, 360])
        self.setCentralWidget(splitter)

        self.canvas.pattern_changed.connect(self._pattern_changed)
        self.canvas.color_picked.connect(self._color_picked)
        self.canvas.cursor_changed.connect(self._cursor_changed)
        self.canvas.pan_requested.connect(self._pan_canvas)
        self.canvas.reference_transform_changed.connect(self._reference_transform_changed)
        self.palette_panel.color_selected.connect(self._color_picked)
        self.palette_panel.palette_changed.connect(self._palette_changed)
        self.palette_panel.new_palette_requested.connect(self.new_blank_palette)
        self.palette_panel.delete_color_requested.connect(self.delete_palette_color)
        self.navigator.zoom_changed.connect(self.canvas.set_zoom)
        self.canvas.zoom_changed.connect(self.navigator.set_zoom_value)

    def _action_button(self, action: QAction, text: str | None = None, *, object_name: str | None = None) -> QPushButton:
        button = QPushButton(text or action.text())
        shortcut = action.shortcut().toString(QKeySequence.NativeText)
        if shortcut:
            button.setToolTip(shortcut)
        button.clicked.connect(lambda checked=False, selected=action: selected.trigger())
        if object_name:
            button.setObjectName(object_name)
        return button

    def _build_left_sidebar(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("leftSidebar")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        title = QLabel("Exhibition of\nFantastic Images")
        title.setObjectName("appTitle")
        layout.addWidget(title)
        layout.addWidget(self.navigator)

        workflow = QGroupBox("工作流")
        workflow_layout = QVBoxLayout(workflow)
        workflow_layout.addWidget(self._action_button(self.action_import_image, "导入参考图片", object_name="primaryButton"))
        workflow_layout.addWidget(self._action_button(self.action_convert, "生成像素画", object_name="primaryButton"))
        export_row = QHBoxLayout()
        export_row.addWidget(self._action_button(self.action_export_png, "PNG"))
        export_row.addWidget(self._action_button(self.action_export_pdf, "PDF"))
        export_row.addWidget(self._action_button(self.action_export_csv, "CSV"))
        workflow_layout.addLayout(export_row)
        layout.addWidget(workflow)

        edit_group = QGroupBox("编辑")
        edit_layout = QGridLayout(edit_group)
        edit_layout.addWidget(self._action_button(self.action_undo), 0, 0)
        edit_layout.addWidget(self._action_button(self.action_redo), 0, 1)
        edit_layout.addWidget(self._action_button(self.action_resize, "画布大小"), 1, 0, 1, 2)
        layout.addWidget(edit_group)

        project_group = QGroupBox("项目")
        project_layout = QVBoxLayout(project_group)
        self.project_summary = QLabel()
        self.project_summary.setObjectName("detailLabel")
        self.project_summary.setWordWrap(True)
        project_layout.addWidget(self.project_summary)
        layout.addWidget(project_group)

        layout.addStretch(1)
        panel.setMinimumWidth(220)
        panel.setMaximumWidth(280)
        return panel

    def _build_tools_tab(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        group = QGroupBox("绘制工具")
        tools_layout = QVBoxLayout(group)
        self.tool_buttons: dict[str, QPushButton] = {}
        for key, label, shortcut in (
            ("pan", "查看 / 拖动画布 (V)", "V"),
            ("reference", "调整参考图 (R)", "R"),
            ("pen", "画笔 (B)", "B"),
            ("eraser", "橡皮擦 (E)", "E"),
            ("fill", "区域填充 (F)", "F"),
            ("eyedropper", "吸管 (I)", "I"),
        ):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setShortcut(shortcut)
            button.clicked.connect(lambda checked=False, name=key: self.set_tool(name))
            tools_layout.addWidget(button)
            self.tool_buttons[key] = button
        self.tool_buttons["pan"].setChecked(True)
        layout.addWidget(group)

        display = QGroupBox("显示")
        display_layout = QFormLayout(display)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setValue(35)
        self.opacity_slider.valueChanged.connect(self._opacity_changed)
        self.grid_checkbox = QCheckBox("显示网格")
        self.grid_checkbox.setChecked(True)
        self.grid_checkbox.toggled.connect(self._grid_toggled)
        display_layout.addRow("参考图透明度", self.opacity_slider)
        display_layout.addRow("", self.grid_checkbox)
        layout.addWidget(display)
        layout.addStretch(1)
        return panel

    def _build_convert_tab(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        note = QLabel("导入图片后，先在画布中调整取样区域，再使用当前色盘生成像素画。")
        note.setWordWrap(True)
        layout.addWidget(note)

        image_group = QGroupBox("图片转换")
        image_layout = QVBoxLayout(image_group)
        image_layout.addWidget(self._action_button(self.action_import_image, "导入参考图片"))
        image_layout.addWidget(self._action_button(self.action_convert, "生成像素画", object_name="primaryButton"))
        layout.addWidget(image_group)

        palette_group = QGroupBox("色盘提取")
        palette_layout = QVBoxLayout(palette_group)
        palette_layout.addWidget(self._action_button(self.action_grid_clipboard, "从剪贴板截图提取色盘"))
        palette_layout.addWidget(self._action_button(self.action_grid_file, "从截图文件提取色盘"))
        palette_layout.addWidget(self._action_button(self.action_kmeans, "从参考图执行 K-Means"))
        layout.addWidget(palette_group)

        export_group = QGroupBox("导出")
        export_layout = QVBoxLayout(export_group)
        export_layout.addWidget(self._action_button(self.action_export_png, "导出 PNG"))
        export_layout.addWidget(self._action_button(self.action_export_pdf, "导出 PDF"))
        export_layout.addWidget(self._action_button(self.action_export_csv, "导出用量 CSV"))
        layout.addWidget(export_group)
        layout.addStretch(1)
        return panel

    def _build_stats_tab(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.stats_summary = QLabel()
        self.stats_table = QTableWidget(0, 4)
        self.stats_table.setHorizontalHeaderLabels(["颜色", "编号", "HEX", "数量"])
        self.stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stats_table.verticalHeader().setVisible(False)
        layout.addWidget(self.stats_summary)
        layout.addWidget(self.stats_table, 1)
        return panel

    def _bind_project(self, project: Project) -> None:
        self.project = project
        self.undo_stack.clear()
        self.palette_panel.set_palette(project.palette)
        self.canvas.set_document(project.pattern, project.palette, png_bytes_to_qimage(project.source_image_png))
        self.canvas.set_reference_transform(project.metadata.get("sourceTransform"))
        self.canvas.reference_opacity = project.reference_opacity
        self.opacity_slider.setValue(round(project.reference_opacity * 100))
        self._refresh_views()
        self._update_title()

    def set_tool(self, name: str) -> None:
        self.canvas.tool = name
        self.canvas.update_cursor()
        for key, button in self.tool_buttons.items():
            button.setChecked(key == name)
        labels = {
            "pan": "查看 / 拖动画布",
            "reference": "调整参考图",
            "pen": "画笔",
            "eraser": "橡皮擦",
            "fill": "区域填充",
            "eyedropper": "吸管",
        }
        self.statusBar().showMessage(f"当前工具：{labels.get(name, name)}", 1800)

    def _pan_canvas(self, dx: int, dy: int) -> None:
        self.scroll.horizontalScrollBar().setValue(self.scroll.horizontalScrollBar().value() - dx)
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().value() - dy)

    def _reference_transform_changed(self) -> None:
        self.project.metadata["sourceTransform"] = self.canvas.reference_transform()
        self._set_dirty(True)

    def _color_picked(self, index: int) -> None:
        if 0 <= index < len(self.project.palette.colors):
            self.canvas.current_color = index
            self.palette_panel.grid.setCurrentRow(index)
            color = self.project.palette.colors[index]
            self.statusBar().showMessage(f"当前颜色：{color.id} {color.hex}", 2000)

    def _cursor_changed(self, x: int, y: int) -> None:
        self.statusBar().showMessage(f"坐标：({x + 1}, {y + 1})  画布：{self.project.pattern.width}×{self.project.pattern.height}")

    def _pattern_changed(self) -> None:
        self.project.pattern = self.canvas.pattern
        self.project.touch()
        self._set_dirty(True)
        self._refresh_views()

    def _palette_changed(self) -> None:
        self.project.touch()
        self._set_dirty(True)
        self.canvas.update()
        self._refresh_views()

    def _refresh_views(self) -> None:
        self.navigator.set_preview(self.project.pattern, self.project.palette)
        counts = self.project.pattern.usage_counts()
        self.stats_summary.setText(
            f"画布：{self.project.pattern.width}×{self.project.pattern.height}　"
            f"已用格子：{sum(counts.values())}　颜色数：{len(counts)}"
        )
        self.stats_table.setRowCount(len(counts))
        for row, (index, count) in enumerate(sorted(counts.items(), key=lambda item: -item[1])):
            color = self.project.palette.colors[index]
            swatch = QTableWidgetItem()
            swatch.setBackground(QBrush(QColor(*color.rgb)))
            self.stats_table.setItem(row, 0, swatch)
            self.stats_table.setItem(row, 1, QTableWidgetItem(color.id))
            self.stats_table.setItem(row, 2, QTableWidgetItem(color.hex))
            self.stats_table.setItem(row, 3, QTableWidgetItem(str(count)))
        self.stats_table.resizeColumnsToContents()
        if hasattr(self, "project_summary"):
            source = self.project.source_image_name or "未导入参考图"
            enabled = sum(1 for color in self.project.palette.colors if color.enabled)
            self.project_summary.setText(
                f"{self.project.name}\n"
                f"画布：{self.project.pattern.width}×{self.project.pattern.height}\n"
                f"已用格子：{sum(counts.values())}\n"
                f"色盘：{self.project.palette.name}\n"
                f"颜色：{enabled}/{len(self.project.palette.colors)} 启用\n"
                f"参考图：{source}"
            )

    def _opacity_changed(self, value: int) -> None:
        self.project.reference_opacity = value / 100
        self.canvas.reference_opacity = value / 100
        self.canvas.update()
        self._set_dirty(True)

    def _grid_toggled(self, checked: bool) -> None:
        self.canvas.grid_visible = checked
        self.canvas.update()

    def _set_dirty(self, dirty: bool) -> None:
        self.dirty = dirty
        self._update_title()

    def _update_title(self) -> None:
        suffix = " *" if self.dirty else ""
        path = f" — {self.project_path.name}" if self.project_path else ""
        self.setWindowTitle(f"{APP_NAME}{path}{suffix}")

    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        result = QMessageBox.question(
            self,
            "未保存修改",
            "当前项目有未保存修改。是否先保存？",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if result == QMessageBox.Save:
            return self.save()
        return result == QMessageBox.Discard

    def new_project(self) -> None:
        if not self._confirm_discard():
            return
        self.project_path = None
        self._bind_project(Project("未命名项目", load_mard_palette(), Pattern.blank()))
        self._set_dirty(False)

    def open_project(self) -> None:
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "打开项目", "", f"BeadPixel 项目 (*{PROJECT_EXTENSION})")
        if not path:
            return
        try:
            project = load_project(path)
            self.project_path = Path(path)
            self._bind_project(project)
            self._set_dirty(False)
        except Exception as exc:
            QMessageBox.critical(self, "打开失败", str(exc))

    def save(self) -> bool:
        if self.project_path is None:
            return self.save_as()
        try:
            self.project.pattern = self.canvas.pattern
            save_project(self.project, self.project_path)
            self._set_dirty(False)
            self.statusBar().showMessage("项目已保存", 2000)
            return True
        except Exception as exc:
            QMessageBox.critical(self, "保存失败", str(exc))
            return False

    def save_as(self) -> bool:
        path, _ = QFileDialog.getSaveFileName(self, "保存项目", f"{self.project.name}{PROJECT_EXTENSION}", f"BeadPixel 项目 (*{PROJECT_EXTENSION})")
        if not path:
            return False
        if not path.lower().endswith(PROJECT_EXTENSION):
            path += PROJECT_EXTENSION
        self.project_path = Path(path)
        self.project.name = self.project_path.stem
        return self.save()

    def import_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入参考图片", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        try:
            with Image.open(path) as opened:
                image = normalize_to_srgb(opened)
                self.project.source_image_png = pil_to_png_bytes(image)
                self.project.source_image_name = Path(path).name
            self.canvas.source_image = png_bytes_to_qimage(self.project.source_image_png)
            self.canvas.reset_reference_transform()
            self.project.metadata["sourceTransform"] = self.canvas.reference_transform()
            self.canvas.update()
            self.set_tool("reference")
            self._set_dirty(True)
            self.statusBar().showMessage("参考图片已导入。拖动图片并使用 Ctrl+滚轮调整取样区域。", 3500)
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", str(exc))

    def _source_pil(self) -> Image.Image | None:
        if not self.project.source_image_png:
            QMessageBox.information(self, "缺少图片", "请先导入参考图片。")
            return None
        return Image.open(io.BytesIO(self.project.source_image_png)).convert("RGBA")

    def convert_source_image(self) -> None:
        if not self.project.source_image_png:
            QMessageBox.information(self, "缺少图片", "请先导入参考图片。")
            return
        dialog = ConversionDialog(self.project.pattern.width, self.project.pattern.height, self)
        if dialog.exec() != QDialog.Accepted:
            return
        width, height, options = dialog.values()
        view = self.canvas.render_reference_view(width, height)
        image = qimage_to_pil(view) if view is not None else self._source_pil()
        if image is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pattern = convert_image_to_pattern(image, width, height, self.project.palette, options)
        except Exception as exc:
            QMessageBox.critical(self, "转换失败", str(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()
        if (width, height) != (self.project.pattern.width, self.project.pattern.height):
            self.project.pattern = pattern
            self.canvas.set_document(pattern, self.project.palette, self.canvas.source_image)
            self.undo_stack.clear()
        else:
            self.canvas.replace_pattern(pattern, "图片转像素画")
        self.project.pattern = self.canvas.pattern
        self._set_dirty(True)
        self._refresh_views()

    def resize_board(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("调整画布")
        w = QSpinBox(); w.setRange(1, 512); w.setValue(self.project.pattern.width)
        h = QSpinBox(); h.setRange(1, 512); h.setValue(self.project.pattern.height)
        form = QFormLayout(); form.addRow("宽度", w); form.addRow("高度", h)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog); layout.addLayout(form); layout.addWidget(buttons)
        if dialog.exec() == QDialog.Accepted:
            pattern = self.project.pattern.resized(w.value(), h.value())
            self.project.pattern = pattern
            self.canvas.set_document(pattern, self.project.palette, self.canvas.source_image)
            self.undo_stack.clear()
            self._set_dirty(True)
            self._refresh_views()

    def _replace_palette(self, palette: Palette) -> bool:
        has_cells = bool((self.project.pattern.cells >= 0).any())
        if has_cells:
            result = QMessageBox.question(
                self,
                "替换色盘",
                "替换色盘会清空当前图案，以避免颜色索引指向错误。是否继续？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if result != QMessageBox.Yes:
                return False
            self.project.pattern = Pattern.blank(self.project.pattern.width, self.project.pattern.height)
        self.project.palette = palette
        self.palette_panel.set_palette(palette)
        self.canvas.set_document(self.project.pattern, palette, self.canvas.source_image)
        self.canvas.set_reference_transform(self.project.metadata.get("sourceTransform"))
        self.undo_stack.clear()
        self._set_dirty(True)
        self._refresh_views()
        return True

    def new_blank_palette(self) -> None:
        palette = Palette(
            id=f"palette:{uuid4()}",
            name="自定义空白色盘",
            colors=[],
            source_type="MANUAL",
            metadata={"createdBy": APP_NAME, "kind": "blank"},
        )
        if not self._replace_palette(palette):
            return
        self.tabs.setCurrentWidget(self.palette_panel)
        self.statusBar().showMessage("已创建空白色盘，可以添加颜色或从剪贴板纯色图取色。", 3000)

    def delete_palette_color(self, index: int) -> None:
        if not (0 <= index < len(self.project.palette.colors)):
            return
        color = self.project.palette.colors[index]
        used_count = int((self.project.pattern.cells == index).sum())
        message = f"确定删除颜色 {color.id} {color.hex} 吗？"
        if used_count:
            message += f"\n\n画布中有 {used_count} 个格子使用它，删除后这些格子会被清空。"
        result = QMessageBox.question(
            self,
            "删除颜色",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if result != QMessageBox.Yes:
            return

        self.project.palette.colors.pop(index)
        cells = self.project.pattern.cells
        cells[cells == index] = EMPTY_CELL
        cells[cells > index] -= 1
        self.canvas.current_color = min(index, max(0, len(self.project.palette.colors) - 1))
        self.canvas.set_document(self.project.pattern, self.project.palette, self.canvas.source_image)
        self.canvas.set_reference_transform(self.project.metadata.get("sourceTransform"))
        self.palette_panel.set_palette(self.project.palette)
        if self.project.palette.colors:
            self.palette_panel.grid.setCurrentRow(self.canvas.current_color)
        self.undo_stack.clear()
        self.project.touch()
        self._set_dirty(True)
        self._refresh_views()
        self.statusBar().showMessage("颜色已删除，画布索引已同步更新。", 2500)

    def import_palette(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入色盘", "", "色盘 (*.beadpalette *.json *.csv)")
        if not path:
            return
        try:
            palette = load_palette_csv(path) if path.lower().endswith(".csv") else load_palette_json(path)
            self._replace_palette(palette)
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", str(exc))

    def export_palette(self) -> None:
        path, selected_filter = QFileDialog.getSaveFileName(self, "导出色盘", f"{self.project.palette.name}.beadpalette", "BeadPixel 色盘 (*.beadpalette);;CSV (*.csv)")
        if not path:
            return
        try:
            if "CSV" in selected_filter or path.lower().endswith(".csv"):
                if not path.lower().endswith(".csv"):
                    path += ".csv"
                save_palette_csv(self.project.palette, path)
            else:
                if not path.lower().endswith((".beadpalette", ".json")):
                    path += ".beadpalette"
                save_palette_json(self.project.palette, path)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))

    def kmeans_from_source(self) -> None:
        image = self._source_pil()
        if image is None:
            return
        dialog = KMeansPaletteDialog(image, self)
        if dialog.exec() == QDialog.Accepted and dialog.result is not None:
            self._replace_palette(dialog.result)

    def grid_palette_from_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择色盘截图", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            QMessageBox.critical(self, "读取失败", "无法读取该图片。")
            return
        self._grid_palette_dialog(image)

    def grid_palette_from_clipboard(self) -> None:
        image = QApplication.clipboard().image()
        if image.isNull():
            QMessageBox.information(self, "剪贴板无图片", "请先截图或复制一张图片，再执行该操作。")
            return
        self._grid_palette_dialog(image)

    def _grid_palette_dialog(self, image: QImage) -> None:
        dialog = GridPaletteDialog(image, self)
        if dialog.exec() == QDialog.Accepted and dialog.result is not None:
            self._replace_palette(dialog.result)

    def export_png_action(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出 PNG", f"{self.project.name}.png", "PNG (*.png)")
        if path:
            try:
                export_png(self.project, path, cell_size=max(12, min(48, self.canvas.cell_size)), show_grid=self.canvas.grid_visible)
            except Exception as exc:
                QMessageBox.critical(self, "导出失败", str(exc))

    def export_csv_action(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出颜色用量", f"{self.project.name}_usage.csv", "CSV (*.csv)")
        if path:
            try:
                export_usage_csv(self.project, path)
            except Exception as exc:
                QMessageBox.critical(self, "导出失败", str(exc))

    def export_pdf_action(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出 PDF", f"{self.project.name}.pdf", "PDF (*.pdf)")
        if path:
            try:
                export_pdf(self.project, path)
            except Exception as exc:
                QMessageBox.critical(self, "导出失败", str(exc))

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            f"关于 {APP_NAME}",
            f"{APP_NAME} {APP_VERSION}\n\n"
            "本地像素画与拼豆图案编辑器。支持 MARD 拼豆色盘、固定色盘图片转换、K-Means 色盘反推、截图网格取色、项目保存和材料统计。",
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        event.accept() if self._confirm_discard() else event.ignore()
