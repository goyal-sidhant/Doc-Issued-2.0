"""
FILE: main.py

PURPOSE: Entry point for the Doc Issued application. Creates the QApplication,
         sets global font (Segoe UI 11pt), enables High DPI scaling, and
         launches the MainWindow.

         Run with:  python main.py

CONTAINS:
- main()  -- Application entry point

DEPENDS ON:
- PyQt5                    -> QApplication
- config/settings.py       -> DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE
- gui/main_window.py       -> MainWindow

USED BY:
- User runs this file directly to start the application

CHANGE LOG:
| Date       | Change                                    | Why                              |
|------------|-------------------------------------------|----------------------------------|
| 28-03-2026 | Created -- entry point with font/DPI setup | Phase 5A: GUI Skeleton           |
"""

import sys

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from config.settings import DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE
from gui.main_window import MainWindow


def main() -> None:
    """
    WHAT:
        Application entry point. Sets up Qt, applies global font and
        High DPI scaling, creates and shows the main window, then
        enters the event loop.

    WHY ADDED:
        Every PyQt5 app needs a QApplication instance and an event loop.
        Global font is set here so every widget inherits Segoe UI 11pt
        without needing per-widget font configuration.

    CALLED BY:
        -> __name__ == "__main__" guard at bottom of this file

    EDGE CASES HANDLED:
        - High DPI displays: Qt.AA_EnableHighDpiScaling prevents
          blurry text and tiny widgets on 4K/HiDPI screens
        - nComputing nodes: different resolutions handled by auto-scaling
          in MainWindow._calculate_window_size()
    """
    # Enable High DPI scaling BEFORE creating QApplication
    # This must be called before QApplication() -- Qt requirement
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)

    # Global font: Segoe UI 11pt (Windows standard)
    app_font = QFont(DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE)
    app.setFont(app_font)

    # Create and show main window
    window = MainWindow()
    window.show()

    # Enter event loop
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
