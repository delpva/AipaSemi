"""
main_window.py
Main chat GUI — messaging app style.
Layout:
  Top bar:    [Mute]  [Search]  [Settings]
  Chat area:  scrollable bubbles (user right, agent left)
  Bottom bar: [Camera] [+] [text input] [Mic]
"""

import json
import os
import threading

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTextEdit, QScrollArea, QLabel,
    QSizePolicy, QFileDialog, QFrame
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon

from agent.agent_core import AgentCore
from agent import tts_handler, stt_handler
from recipes.recipe_manager import find_matching_recipe, execute_recipe

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "settings.json")


def load_settings() -> dict:
    try:
        with open(SETTINGS_FILE) as f:
            return json.load(f)
    except Exception:
        return {"agent_name": "Semi", "user_name": "", "voice": "male", "muted": False}


def save_settings(settings: dict):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)


# ─── Auto-expanding text input ───────────────────────────────────────────────

class ExpandingTextInput(QTextEdit):
    """Single/multi-line input that grows in height as text wraps.
    Enter sends; Shift+Enter inserts a newline."""
    submit = pyqtSignal()

    MIN_HEIGHT = 40
    MAX_HEIGHT = 120

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("Type a message...")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFixedHeight(self.MIN_HEIGHT)
        self.document().contentsChanged.connect(self._adjust_height)

    def _adjust_height(self):
        doc_height = int(self.document().size().height()) + 12
        new_h = max(self.MIN_HEIGHT, min(doc_height, self.MAX_HEIGHT))
        self.setFixedHeight(new_h)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)  # Shift+Enter = newline
            else:
                self.submit.emit()            # Enter = send
        else:
            super().keyPressEvent(event)


# ─── Worker thread for STT transcription ─────────────────────────────────────

class STTWorker(QThread):
    transcription_ready = pyqtSignal(str)

    def __init__(self, recorder):
        super().__init__()
        self.recorder = recorder

    def run(self):
        text = self.recorder.stop()
        self.transcription_ready.emit(text)


# ─── Worker thread for LLM calls ────────────────────────────────────────────

class AgentWorker(QThread):
    response_ready = pyqtSignal(str)
    status_update = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(self, agent: AgentCore, user_text: str):
        super().__init__()
        self.agent = agent
        self.user_text = user_text

    def run(self):
        try:
            response = self.agent.process_message(
                self.user_text,
                status_callback=lambda msg: self.status_update.emit(msg)
            )
            self.response_ready.emit(response)
        except Exception as e:
            self.error_signal.emit(str(e))


# ─── Chat bubble widget ──────────────────────────────────────────────────────

class MessageBubble(QWidget):
    def __init__(self, text: str, sender: str, agent_name: str = "Semi"):
        super().__init__()
        self._build(text, sender, agent_name)

    def _build(self, text: str, sender: str, agent_name: str):
        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 4, 8, 4)

        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setMaximumWidth(480)
        label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)

        name_label = QLabel(sender)
        name_label.setFont(QFont("Arial", 8))
        name_label.setStyleSheet("color: #888888;")

        bubble_layout = QVBoxLayout()
        bubble_layout.setSpacing(2)

        if sender == "You":
            label.setStyleSheet(
                "background-color: #DCF8C6; border-radius: 12px; padding: 8px 12px;"
                "color: #222222; font-size: 13px;"
            )
            name_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            bubble_layout.addWidget(name_label)
            bubble_layout.addWidget(label)
            bubble_widget = QWidget()
            bubble_widget.setLayout(bubble_layout)
            outer.addStretch()
            outer.addWidget(bubble_widget)
        else:
            label.setStyleSheet(
                "background-color: #FFFFFF; border: 1px solid #DDDDDD; border-radius: 12px;"
                "padding: 8px 12px; color: #222222; font-size: 13px;"
            )
            name_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
            name_label.setText(agent_name)
            bubble_layout.addWidget(name_label)
            bubble_layout.addWidget(label)
            bubble_widget = QWidget()
            bubble_widget.setLayout(bubble_layout)
            outer.addWidget(bubble_widget)
            outer.addStretch()


class StatusBubble(QWidget):
    """Small italic status indicator (e.g. 'Searching the web...')"""
    def __init__(self, text: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 2, 8, 2)
        label = QLabel(f"  {text}")
        label.setStyleSheet("color: #999999; font-style: italic; font-size: 12px;")
        layout.addWidget(label)
        layout.addStretch()


# ─── Main Window ─────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.agent = AgentCore()
        self.settings = load_settings()
        self._recorder = None
        self._recording = False
        self._worker = None
        self._stt_worker = None
        self._status_bubble = None

        self.setWindowTitle("AipaSemi")
        self.setMinimumSize(520, 680)
        self.resize(600, 750)
        self._apply_stylesheet()
        self._build_ui()
        self._load_history()
        self._check_first_run()
        self._warmup()

    # ── Stylesheet ──────────────────────────────────────────────────────────

    def _apply_stylesheet(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #F0F0F0; }
            QWidget#central { background-color: #F0F0F0; }
            QScrollArea { background-color: #ECE5DD; border: none; }
            QWidget#chat_container { background-color: #ECE5DD; }
            QFrame#topbar {
                background-color: #128C7E;
                border-bottom: 1px solid #0A6B5F;
            }
            QFrame#bottombar {
                background-color: #F0F0F0;
                border-top: 1px solid #CCCCCC;
            }
            QPushButton#icon_btn {
                background: transparent; border: none;
                font-size: 18px; padding: 4px 8px;
            }
            QPushButton#icon_btn:hover { background-color: rgba(255,255,255,0.15); border-radius: 4px; }
            QPushButton#send_btn {
                background-color: #128C7E; color: white;
                border-radius: 20px; font-size: 18px;
                min-width: 40px; max-width: 40px;
                min-height: 40px; max-height: 40px;
            }
            QPushButton#send_btn:hover { background-color: #0A6B5F; }
            QPushButton#mic_btn {
                background-color: #128C7E; color: white;
                border-radius: 20px; font-size: 18px;
                min-width: 40px; max-width: 40px;
                min-height: 40px; max-height: 40px;
            }
            QPushButton#mic_btn_recording {
                background-color: #E53935; color: white;
                border-radius: 20px; font-size: 18px;
                min-width: 40px; max-width: 40px;
                min-height: 40px; max-height: 40px;
            }
            QTextEdit#text_input {
                border: 1px solid #CCCCCC; border-radius: 12px;
                padding: 8px 14px; font-size: 13px;
                background-color: #FFFFFF;
            }
            QLabel#title_label {
                color: white; font-size: 16px; font-weight: bold;
            }
        """)

    # ── UI Construction ─────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # Top bar
        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(56)
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(8, 4, 8, 4)

        self.mute_btn = QPushButton("🔊")
        self.mute_btn.setObjectName("icon_btn")
        self.mute_btn.setToolTip("Mute/Unmute voice responses")
        self.mute_btn.clicked.connect(self._toggle_mute)

        title_label = QLabel("AipaSemi")
        title_label.setObjectName("title_label")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        search_btn = QPushButton("🔍")
        search_btn.setObjectName("icon_btn")
        search_btn.setToolTip("Search messages")
        search_btn.clicked.connect(self._open_search)

        settings_btn = QPushButton("⚙")
        settings_btn.setObjectName("icon_btn")
        settings_btn.setToolTip("Settings")
        settings_btn.clicked.connect(self._open_settings)

        top_layout.addWidget(self.mute_btn)
        top_layout.addWidget(title_label, 1)
        top_layout.addWidget(search_btn)
        top_layout.addWidget(settings_btn)

        # Chat area
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.chat_container = QWidget()
        self.chat_container.setObjectName("chat_container")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setSpacing(4)
        self.chat_layout.setContentsMargins(0, 8, 0, 8)
        self.chat_layout.addStretch()

        self.chat_scroll.setWidget(self.chat_container)

        # Recording status label (hidden by default)
        self.recording_label = QLabel("🔴  Recording... Release mic to send")
        self.recording_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.recording_label.setStyleSheet(
            "background-color: #FFEBEE; color: #C62828; font-size: 12px;"
            "padding: 4px; font-weight: bold;"
        )
        self.recording_label.setVisible(False)

        # Bottom bar
        bottombar = QFrame()
        bottombar.setObjectName("bottombar")
        bottom_layout = QHBoxLayout(bottombar)
        bottom_layout.setContentsMargins(8, 8, 8, 8)
        bottom_layout.setSpacing(6)

        camera_btn = QPushButton("📷")
        camera_btn.setObjectName("icon_btn")
        camera_btn.setToolTip("Take / attach photo")
        camera_btn.clicked.connect(self._attach_image)

        attach_btn = QPushButton("+")
        attach_btn.setObjectName("icon_btn")
        attach_btn.setToolTip("Attach file")
        attach_btn.setStyleSheet("font-size: 22px; font-weight: bold; color: #555555;")
        attach_btn.clicked.connect(self._attach_file)

        self.text_input = ExpandingTextInput()
        self.text_input.setObjectName("text_input")
        self.text_input.submit.connect(self._send_text)

        self.mic_btn = QPushButton("🎤")
        self.mic_btn.setObjectName("mic_btn")
        self.mic_btn.setToolTip("Hold to speak")
        self.mic_btn.pressed.connect(self._start_recording)
        self.mic_btn.released.connect(self._stop_recording)

        bottom_layout.addWidget(camera_btn)
        bottom_layout.addWidget(attach_btn)
        bottom_layout.addWidget(self.text_input, 1)
        bottom_layout.addWidget(self.mic_btn)

        main_layout.addWidget(topbar)
        main_layout.addWidget(self.chat_scroll, 1)
        main_layout.addWidget(self.recording_label)
        main_layout.addWidget(bottombar)

        self._update_mute_button()

    # ── Message display ─────────────────────────────────────────────────────

    def _add_message(self, text: str, sender: str):
        self.settings = load_settings()
        agent_name = self.settings.get("agent_name", "Semi")
        bubble = MessageBubble(text, sender, agent_name)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, bubble)
        self._scroll_to_bottom()

    def _add_status(self, text: str):
        if self._status_bubble:
            self._remove_status()
        self._status_bubble = StatusBubble(text)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, self._status_bubble)
        self._scroll_to_bottom()

    def _remove_status(self):
        if self._status_bubble:
            self.chat_layout.removeWidget(self._status_bubble)
            self._status_bubble.deleteLater()
            self._status_bubble = None

    def _scroll_to_bottom(self):
        QTimer.singleShot(50, lambda: self.chat_scroll.verticalScrollBar().setValue(
            self.chat_scroll.verticalScrollBar().maximum()
        ))

    def _load_history(self):
        history = self.agent.get_history()
        self.settings = load_settings()
        agent_name = self.settings.get("agent_name", "Semi")
        for entry in history:
            role = entry.get("role")
            content = entry.get("content", "")
            if role == "user":
                self._add_message(content, "You")
            elif role == "assistant":
                self._add_message(content, agent_name)

    # ── Sending messages ────────────────────────────────────────────────────

    def _send_text(self):
        text = self.text_input.toPlainText().strip()
        if not text:
            return
        self.text_input.clear()
        self._handle_input(text)

    def _handle_input(self, text: str):
        self.settings = load_settings()
        self._add_message(text, "You")
        self.text_input.setEnabled(False)
        self.mic_btn.setEnabled(False)

        # Check for recipe match first
        recipe = find_matching_recipe(text)
        if recipe:
            self._run_recipe(recipe, text)
            return

        # Otherwise run the agent
        self._worker = AgentWorker(self.agent, text)
        self._worker.status_update.connect(self._add_status)
        self._worker.response_ready.connect(self._on_agent_response)
        self._worker.error_signal.connect(self._on_agent_error)
        self._worker.start()

    def _on_agent_response(self, response: str):
        self._remove_status()
        self.settings = load_settings()
        agent_name = self.settings.get("agent_name", "Semi")

        if not self.settings.get("muted", False):
            # Start TTS synthesis immediately, delay text bubble so audio leads
            voice = self.settings.get("voice", "male")
            threading.Thread(
                target=tts_handler.speak,
                args=(response, voice, True),
                daemon=True
            ).start()
            QTimer.singleShot(1500, lambda: self._show_response(response, agent_name))
        else:
            self._show_response(response, agent_name)

    def _show_response(self, response: str, agent_name: str):
        self._add_message(response, agent_name)
        self.text_input.setEnabled(True)
        self.mic_btn.setEnabled(True)
        self.text_input.setFocus()

    def _on_agent_error(self, error: str):
        self._remove_status()
        self._add_message(f"[Error: {error}]", "System")
        self.text_input.setEnabled(True)
        self.mic_btn.setEnabled(True)

    # ── Recipe execution ────────────────────────────────────────────────────

    def _run_recipe(self, recipe: dict, original_text: str):
        agent_name = self.settings.get("agent_name", "Semi")
        self._add_message(
            f"Running recipe: {recipe['name']}...",
            agent_name
        )
        output_lines = []

        def on_output(line):
            output_lines.append(line)

        def on_done(returncode):
            result = "\n".join(output_lines) if output_lines else "(No output)"
            self._add_message(f"Recipe output:\n{result}", agent_name)
            self.text_input.setEnabled(True)
            self.mic_btn.setEnabled(True)

        execute_recipe(recipe["id"], on_output=on_output, on_done=on_done)

    # ── Voice input ─────────────────────────────────────────────────────────

    def _start_recording(self):
        if not stt_handler.is_stt_available():
            self._add_message(
                "Speech-to-text is not available. Make sure 'sounddevice' and 'faster-whisper' are installed.",
                "System"
            )
            return
        self._recording = True
        self.mic_btn.setStyleSheet(
            "background-color: #E53935; color: white; border-radius: 20px; font-size: 18px;"
            "min-width: 40px; max-width: 40px; min-height: 40px; max-height: 40px;"
        )
        self.recording_label.setVisible(True)
        self._recorder = stt_handler.AudioRecorder()
        self._recorder.start()

    def _stop_recording(self):
        if not self._recording or not self._recorder:
            return
        self._recording = False
        self.mic_btn.setStyleSheet("")
        self._apply_stylesheet()
        self.recording_label.setVisible(False)
        self._add_status("Transcribing speech...")

        self._stt_worker = STTWorker(self._recorder)
        self._stt_worker.transcription_ready.connect(self._on_transcription)
        self._stt_worker.start()

    def _on_transcription(self, text: str):
        self._remove_status()
        if text:
            self.text_input.setPlainText(text)
            self._send_text()
        else:
            self._add_message(
                "(Could not understand audio — please hold the mic button while speaking, then release)",
                "System"
            )

    # ── Attachments ─────────────────────────────────────────────────────────

    def _attach_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Attach File", "", "All Files (*)")
        if path:
            self._handle_input(f"[Attached file: {os.path.basename(path)}] Please look at this file: {path}")

    def _attach_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Attach Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif)"
        )
        if path:
            self._handle_input(f"[Attached image: {os.path.basename(path)}] Please describe this image: {path}")

    # ── Mute ────────────────────────────────────────────────────────────────

    def _toggle_mute(self):
        self.settings = load_settings()
        self.settings["muted"] = not self.settings.get("muted", False)
        save_settings(self.settings)
        self._update_mute_button()

    def _update_mute_button(self):
        self.settings = load_settings()
        self.mute_btn.setText("🔇" if self.settings.get("muted") else "🔊")

    # ── Search ──────────────────────────────────────────────────────────────

    def _open_search(self):
        from gui.search_dialog import SearchDialog
        dlg = SearchDialog(self.agent.get_history(), self)
        dlg.exec()

    # ── Settings ────────────────────────────────────────────────────────────

    def _open_settings(self):
        from gui.settings_window import SettingsWindow
        win = SettingsWindow(self)
        win.settings_changed.connect(self._on_settings_changed)
        win.history_cleared.connect(self._on_history_cleared)
        win.exec()

    def _on_settings_changed(self):
        self.settings = load_settings()
        self._update_mute_button()
        agent_name = self.settings.get("agent_name", "Semi")
        self.setWindowTitle(f"AipaSemi — {agent_name}")

    def _on_history_cleared(self):
        """Clear the chat display and agent memory immediately."""
        self.agent.clear_chat_history()
        # Remove all message bubbles from the layout
        while self.chat_layout.count() > 1:  # keep the trailing stretch
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    # ── First-run setup ──────────────────────────────────────────────────────

    def _check_first_run(self):
        self.settings = load_settings()
        if self.settings.get("first_run", True):
            QTimer.singleShot(500, self._run_first_time_setup)

    def _run_first_time_setup(self):
        from gui.setup_dialog import SetupDialog
        dlg = SetupDialog(self.agent, self)
        dlg.setup_complete.connect(self._on_setup_complete)
        dlg.exec()

    def _on_setup_complete(self, user_name: str, agent_name: str, voice: str):
        self.settings = load_settings()
        self.settings["user_name"] = user_name
        self.settings["agent_name"] = agent_name
        self.settings["voice"] = voice
        self.settings["first_run"] = False
        save_settings(self.settings)
        self.setWindowTitle(f"AipaSemi — {agent_name}")
        self._add_message(
            f"Hi {user_name}! I'm {agent_name}. How can I help you today?",
            agent_name
        )

    # ── Window close ────────────────────────────────────────────────────────

    def _warmup(self):
        """Pre-load TTS voice model in the background."""
        def _run():
            try:
                settings = load_settings()
                tts_handler.preload(settings.get("voice", "male"))
            except Exception as e:
                print(f"[Warmup TTS] {e}")

        threading.Thread(target=_run, daemon=True).start()

    def closeEvent(self, event):
        event.accept()
