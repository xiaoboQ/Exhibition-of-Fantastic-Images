from __future__ import annotations

APP_STYLESHEET = r"""
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI";
    font-size: 10pt;
}
QMainWindow, QDialog {
    background: #1d232b;
    color: #e6edf3;
}
#leftSidebar {
    background: #202428;
    border-right: 1px solid #111519;
}
#appTitle {
    color: #f0f5f4;
    font-size: 14pt;
    font-weight: 700;
    padding: 2px 0 6px 2px;
}
#detailLabel {
    background: #171b20;
    color: #d9e3ea;
    border: 1px solid #333b44;
    border-radius: 6px;
    padding: 8px;
}
QMenuBar {
    background: #171c22;
    color: #dbe5ec;
    border-bottom: 1px solid #2c3440;
}
QMenuBar::item {
    padding: 6px 10px;
}
QMenuBar::item:selected {
    background: #27313c;
}
QMenu {
    background: #202731;
    color: #e6edf3;
    border: 1px solid #394452;
}
QMenu::item {
    padding: 7px 24px;
}
QMenu::item:selected {
    background: #17a7a6;
    color: #ffffff;
}
QToolBar {
    background: #202731;
    border: none;
    border-bottom: 1px solid #313b47;
    spacing: 6px;
    padding: 7px 8px;
}
QToolButton, QPushButton {
    background: #303945;
    color: #eef5f8;
    border: 1px solid #43505f;
    border-radius: 5px;
    min-height: 24px;
    padding: 6px 12px;
}
QPushButton#primaryButton {
    background: #17a7a6;
    color: #ffffff;
    border-color: #2bc8c5;
    font-weight: 600;
}
QPushButton#primaryButton:hover {
    background: #1eb8b5;
}
QPushButton#dangerButton {
    background: #4a3036;
    color: #ffe8eb;
    border-color: #8c4c58;
}
QPushButton#dangerButton:hover {
    background: #6a3843;
    border-color: #c76070;
}
QToolButton:hover, QPushButton:hover {
    background: #3a4654;
    border-color: #5b6a7a;
}
QToolButton:pressed, QPushButton:pressed {
    background: #1f8689;
}
QToolButton:checked, QPushButton:checked {
    background: #16a6a5;
    color: #ffffff;
    border-color: #28d0cd;
}
QSplitter::handle {
    background: #10151a;
}
QSplitter::handle:horizontal {
    width: 1px;
}
QGroupBox, QTabWidget::pane {
    background: #242a31;
    color: #e7eef4;
    border: 1px solid #394552;
    border-radius: 7px;
}
QGroupBox {
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    color: #b9c8d4;
    padding: 0 5px;
}
QTabWidget::pane {
    border-top-left-radius: 0;
}
QTabBar::tab {
    background: #1a2028;
    color: #c7d3dc;
    padding: 8px 14px;
    border: 1px solid #303a45;
    border-bottom: none;
}
QTabBar::tab:selected {
    background: #16a6a5;
    color: #ffffff;
}
QLabel, QCheckBox, QRadioButton {
    color: #dce6ed;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
}
QCheckBox::indicator:unchecked {
    background: #151a20;
    border: 1px solid #536170;
    border-radius: 3px;
}
QCheckBox::indicator:checked {
    background: #16a6a5;
    border: 1px solid #24cecb;
    border-radius: 3px;
}
QSpinBox, QDoubleSpinBox, QComboBox, QLineEdit {
    background: #151a20;
    color: #eef5f8;
    border: 1px solid #43505f;
    border-radius: 5px;
    padding: 5px 7px;
    selection-background-color: #16a6a5;
}
QComboBox::drop-down {
    border: 0;
    width: 22px;
}
QSlider::groove:horizontal {
    height: 5px;
    background: #4c5864;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    width: 16px;
    margin: -6px 0;
    background: #effefd;
    border: 2px solid #16a6a5;
    border-radius: 8px;
}
QListWidget, QTableWidget {
    background: #171b20;
    color: #e7eef4;
    border: 1px solid #303a45;
    border-radius: 6px;
    alternate-background-color: #202731;
}
QListWidget::item {
    color: #e7eef4;
}
QListWidget::item:selected {
    background: #16a6a5;
    color: #ffffff;
}
QHeaderView::section {
    background: #202731;
    color: #c9d5de;
    border: none;
    border-right: 1px solid #333e4a;
    padding: 5px;
}
QScrollArea {
    border: none;
    background: #141920;
}
QScrollBar:vertical, QScrollBar:horizontal {
    background: #151a20;
    border: none;
}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: #465564;
    border-radius: 4px;
}
QScrollBar::handle:hover {
    background: #5b6b7c;
}
QStatusBar {
    background: #171c22;
    color: #cbd6df;
    border-top: 1px solid #2c3440;
}
"""
