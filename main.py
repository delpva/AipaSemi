#!/usr/bin/env python3
"""
main.py
Entry point for AipaSemi.
Launches the PyQt6 GUI.
"""

import sys
import os

# Ensure the project root is on the Python path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("AipaSemi")
    app.setOrganizationName("AipaSemi")

    # Set a clean default font
    font = QFont("Arial", 11)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
