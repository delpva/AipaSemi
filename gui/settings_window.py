"""
settings_window.py
Settings dialog (opened via the gear icon).
  - Storage display (used / available)
  - Voice preference toggle: Semi (male) / AiPA (female)
  - Turn on at Startup toggle
  - Delete all Chat History toggle (with confirmation, auto-resets to No)
  - View Recipes button
  - Shutdown Application button
"""

import json
import os
import shutil

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QMessageBox, QSizePolicy, QWidget
)
from PyQt6.QtCore import Qt, pyqtSignal, QPropertyAnimation, QEasingCurve, pyqtProperty, QRectF
from PyQt6.QtGui import QFont, QPainter, QColor

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "settings.json")
HISTORY_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "chat_history.json")
APP_DIR = os.path.dirname(os.path.dirname(__file__))


def load_settings() -> dict:
    try:
        with open(SETTINGS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(s: dict):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=2)


def _dir_size(path: str) -> int:
    """Return total size in bytes of all files under path."""
    total = 0
    try:
        for dp, _, filenames in os.walk(path):
            for f in filenames:
                try:
                    total += os.path.getsize(os.path.join(dp, f))
                except Exception:
                    pass
    except Exception:
        pass
    return total


def get_storage_info() -> tuple[str, str]:
    """Returns (used_str, available_str) including all app data and models."""
    try:
        _, _, free = shutil.disk_usage(APP_DIR)

        if os.name == "nt":
            dirs = {
                "App":    APP_DIR,
                "Models": os.path.join(os.path.expanduser("~"), ".ollama", "models"),
                "Voices": os.path.join(os.environ.get("LOCALAPPDATA", ""), "AipaSemi"),
                "STT":    os.path.join(os.environ.get("LOCALAPPDATA", ""), "huggingface"),
            }
        else:
            dirs = {
                "App":    APP_DIR,
                "Models": os.path.expanduser("~/.ollama/models"),
                "Voices": os.path.expanduser("~/.local/share/aipasemi"),
                "STT":    os.path.expanduser("~/.cache/huggingface"),
            }
        total_used = sum(_dir_size(d) for d in dirs.values())

        def fmt(b):
            if b >= 1_000_000_000:
                return f"{b / 1_000_000_000:.1f}GB"
            elif b >= 1_000_000:
                return f"{b / 1_000_000:.1f}MB"
            else:
                return f"{b / 1_000:.1f}KB"

        return fmt(total_used), fmt(free)
    except Exception:
        return "?", "?"


class ToggleSwitchTrack(QWidget):
    """iOS-style painted toggle knob with smooth animation."""
    toggled = pyqtSignal(bool)

    def __init__(self, active_right: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedSize(50, 26)
        self._active_right = active_right
        self._knob_position = 1.0 if active_right else 0.0
        self._animation = QPropertyAnimation(self, b"knob_position")
        self._animation.setDuration(200)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def _get_knob_position(self) -> float:
        return self._knob_position

    def _set_knob_position(self, value: float):
        self._knob_position = value
        self.update()

    knob_position = pyqtProperty(float, _get_knob_position, _set_knob_position)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Track
        track_color = QColor("#25D366") if self._active_right else QColor("#CCCCCC")
        p.setBrush(track_color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)

        # Knob
        knob_diameter = h - 4
        knob_x = 2 + self._knob_position * (w - knob_diameter - 4)
        knob_y = 2
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(knob_x, knob_y, knob_diameter, knob_diameter))
        p.end()

    def mousePressEvent(self, event):
        self._active_right = not self._active_right
        self._animation.setStartValue(self._knob_position)
        self._animation.setEndValue(1.0 if self._active_right else 0.0)
        self._animation.start()
        self.toggled.emit(self._active_right)

    def set_state(self, active_right: bool):
        self._active_right = active_right
        self._knob_position = 1.0 if active_right else 0.0
        self.update()


class ToggleSwitch(QWidget):
    """Composite toggle switch with left/right labels and iOS-style track."""
    toggled = pyqtSignal(bool)

    def __init__(self, left_label: str, right_label: str, active_right: bool = False):
        super().__init__()
        self._left_text = left_label
        self._right_text = right_label

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._left_label = QLabel(left_label)
        self._left_label.setStyleSheet("font-size: 12px;")
        self._track = ToggleSwitchTrack(active_right)
        self._right_label = QLabel(right_label)
        self._right_label.setStyleSheet("font-size: 12px;")

        layout.addWidget(self._left_label)
        layout.addWidget(self._track)
        layout.addWidget(self._right_label)
        layout.addStretch()

        self._update_label_colors(active_right)
        self._track.toggled.connect(self._on_toggled)

    def _on_toggled(self, active_right: bool):
        self._update_label_colors(active_right)
        self.toggled.emit(active_right)

    def _update_label_colors(self, active_right: bool):
        active = "color: #333333; font-weight: bold; font-size: 12px;"
        inactive = "color: #999999; font-size: 12px;"
        self._left_label.setStyleSheet(inactive if active_right else active)
        self._right_label.setStyleSheet(active if active_right else inactive)

    @property
    def is_right(self) -> bool:
        return self._track._active_right

    def set_state(self, active_right: bool):
        self._track.set_state(active_right)
        self._update_label_colors(active_right)


class SettingsWindow(QDialog):
    settings_changed = pyqtSignal()
    history_cleared = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(400)
        self.setModal(True)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #FAFAFA; }
            QLabel#section_label { font-size: 11px; color: #888888; margin-top: 8px; }
            QLabel#value_label { font-size: 13px; color: #222222; font-weight: bold; }
            QFrame#divider { background-color: #E0E0E0; max-height: 1px; }
            QPushButton#recipes_btn {
                background-color: #4CAF50; color: white;
                border-radius: 6px; font-size: 14px; font-weight: bold;
                padding: 10px 20px;
            }
            QPushButton#recipes_btn:hover { background-color: #388E3C; }
            QPushButton#shutdown_btn {
                background-color: transparent; color: #E53935;
                border: none; font-size: 28px;
            }
            QPushButton#shutdown_btn:hover { color: #B71C1C; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 20, 24, 20)

        # Title
        title = QLabel("USER Settings")
        title.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        layout.addWidget(title)

        layout.addWidget(self._divider())

        # Storage
        used, available = get_storage_info()
        storage_layout = QHBoxLayout()
        used_label = QLabel(f"<b>{used}</b> used")
        avail_label = QLabel(f"<b>{available}</b> available")
        storage_layout.addWidget(used_label)
        storage_layout.addStretch()
        storage_layout.addWidget(avail_label)
        layout.addLayout(storage_layout)

        layout.addWidget(self._divider())

        # Voice preference
        s = load_settings()
        voice_label = QLabel("Voice Preference")
        voice_label.setObjectName("section_label")
        layout.addWidget(voice_label)

        self.voice_toggle = ToggleSwitch("Semi (Male)", "AiPA (Female)", active_right=(s.get("voice") == "female"))
        layout.addWidget(self.voice_toggle, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self._divider())

        # Startup
        startup_label = QLabel("Turn on at Startup")
        startup_label.setObjectName("section_label")
        layout.addWidget(startup_label)

        self.startup_toggle = ToggleSwitch("No\n(default)", "Yes", active_right=s.get("startup", False))
        layout.addWidget(self.startup_toggle, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self._divider())

        # Delete chat history
        history_label = QLabel("Delete all Chat History")
        history_label.setObjectName("section_label")
        layout.addWidget(history_label)

        self.history_toggle = ToggleSwitch("No\n(default)", "Yes", active_right=False)
        self.history_toggle.toggled.connect(self._on_delete_history_clicked)
        layout.addWidget(self.history_toggle, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self._divider())

        # View Recipes button
        recipes_btn = QPushButton("View Recipes")
        recipes_btn.setObjectName("recipes_btn")
        recipes_btn.clicked.connect(self._open_recipes)
        layout.addWidget(recipes_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        # Shutdown button
        shutdown_btn = QPushButton("⏻")
        shutdown_btn.setObjectName("shutdown_btn")
        shutdown_btn.setToolTip("Shutdown Application")
        shutdown_btn.clicked.connect(self._shutdown)
        layout.addWidget(shutdown_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        # Save button
        save_btn = QPushButton("Save & Close")
        save_btn.setStyleSheet(
            "background-color: #128C7E; color: white; border-radius: 6px;"
            "font-size: 13px; padding: 8px 20px;"
        )
        save_btn.clicked.connect(self._save_and_close)
        layout.addWidget(save_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setObjectName("divider")
        line.setFrameShape(QFrame.Shape.HLine)
        return line

    def _on_delete_history_clicked(self, _active_right=None):
        # First confirmation
        reply = QMessageBox.question(
            self, "Delete Chat History",
            "Are you sure you want to delete ALL chat history? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            self.history_toggle.set_state(False)
            return

        # Second confirmation
        reply2 = QMessageBox.question(
            self, "Confirm Delete",
            "This will permanently erase all conversations. Proceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply2 != QMessageBox.StandardButton.Yes:
            self.history_toggle.set_state(False)
            return

        # Delete
        try:
            with open(HISTORY_FILE, "w") as f:
                json.dump([], f)
        except Exception:
            pass

        self.history_toggle.set_state(False)  # Auto-reset to No
        QMessageBox.information(self, "Done", "Chat history has been deleted.")
        self.history_cleared.emit()
        self.settings_changed.emit()

    def _open_recipes(self):
        from gui.recipes_window import RecipesWindow
        win = RecipesWindow(self)
        win.exec()

    def _shutdown(self):
        reply = QMessageBox.question(
            self, "Shutdown",
            "Are you sure you want to close AipaSemi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            import sys
            self._save_settings_now()
            sys.exit(0)

    def _save_settings_now(self):
        s = load_settings()
        s["voice"] = "female" if self.voice_toggle.is_right else "male"
        s["agent_name"] = "AiPA" if self.voice_toggle.is_right else "Semi"
        s["startup"] = self.startup_toggle.is_right
        save_settings(s)
        self._apply_startup_setting(s["startup"])

    def _apply_startup_setting(self, enabled: bool):
        """Create or remove a Windows Startup shortcut (.lnk)."""
        app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        main_py = os.path.join(app_dir, "main.py")

        if os.name == "nt":
            import sys
            startup_dir = os.path.join(
                os.environ.get("APPDATA", ""),
                "Microsoft", "Windows", "Start Menu", "Programs", "Startup"
            )
            lnk_path = os.path.join(startup_dir, "AipaSemi.lnk")

            if enabled:
                try:
                    import win32com.client
                    shell = win32com.client.Dispatch("WScript.Shell")
                    shortcut = shell.CreateShortCut(lnk_path)
                    shortcut.TargetPath = sys.executable
                    shortcut.Arguments = f'"{main_py}"'
                    shortcut.WorkingDirectory = app_dir
                    shortcut.Description = "AipaSemi AI Assistant"
                    shortcut.save()
                except Exception as e:
                    print(f"[Startup] Could not create shortcut: {e}")
            else:
                if os.path.exists(lnk_path):
                    os.unlink(lnk_path)
        else:
            # Linux fallback (for dev/testing)
            autostart_dir = os.path.expanduser("~/.config/autostart")
            desktop_file = os.path.join(autostart_dir, "aipasemi.desktop")

            if enabled:
                os.makedirs(autostart_dir, exist_ok=True)
                with open(desktop_file, "w") as f:
                    f.write(f"""[Desktop Entry]
Type=Application
Name=AipaSemi
Exec=python3 {main_py}
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
""")
            else:
                if os.path.exists(desktop_file):
                    os.unlink(desktop_file)

    def _save_and_close(self):
        self._save_settings_now()
        self.settings_changed.emit()
        self.accept()
