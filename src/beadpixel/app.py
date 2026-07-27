from __future__ import annotations

import sys

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from beadpixel.constants import APP_NAME, APP_VERSION
from beadpixel.ui.main_window import MainWindow
from beadpixel.ui.theme import APP_STYLESHEET


def main() -> int:
    QCoreApplication.setOrganizationName("BeadPixel")
    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setApplicationVersion(APP_VERSION)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(APP_STYLESHEET)
    window = MainWindow()
    window.show()
    return app.exec()
