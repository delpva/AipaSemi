"""
setup_dialog.py
First-run setup wizard.
Asks the user's name, preferred agent name, and voice preference.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont


class SetupDialog(QDialog):
    setup_complete = pyqtSignal(str, str, str)  # user_name, agent_name, voice

    def __init__(self, agent, parent=None):
        super().__init__(parent)
        self.agent = agent
        self.setWindowTitle("Welcome to AipaSemi")
        self.setMinimumWidth(420)
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #FAFAFA; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 8px;
                padding: 10px 14px; font-size: 14px;
            }
            QLabel#greeting { font-size: 18px; font-weight: bold; color: #128C7E; }
            QLabel#sub { font-size: 13px; color: #555555; }
            QPushButton#voice_btn {
                border: 2px solid #CCCCCC; border-radius: 10px;
                font-size: 13px; padding: 10px 16px; background: #FFFFFF;
            }
            QPushButton#voice_btn_selected {
                border: 2px solid #128C7E; border-radius: 10px;
                font-size: 13px; padding: 10px 16px;
                background: #E8F5E9; color: #128C7E; font-weight: bold;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)

        # Greeting
        greeting = QLabel("Hi! I'm Semi, your AI assistant.")
        greeting.setObjectName("greeting")
        greeting.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(greeting)

        sub = QLabel(
            "Let's set things up quickly so I can help you better.\n"
            "This will only take a moment."
        )
        sub.setObjectName("sub")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        layout.addWidget(sub)

        layout.addWidget(self._divider())

        # User name
        name_label = QLabel("What's your name?")
        name_label.setFont(QFont("Arial", 13))
        layout.addWidget(name_label)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter your name...")
        layout.addWidget(self.name_input)

        layout.addWidget(self._divider())

        # Agent name
        agent_label = QLabel("What would you like to call me?")
        agent_label.setFont(QFont("Arial", 13))
        layout.addWidget(agent_label)

        agent_sub = QLabel(
            "Default: Semi (male voice, pronounced Sim-ee)\n"
            "Or type 'Aipa' to use a female voice (pronounced Aye-pa)\n"
            "Or enter any other name you prefer."
        )
        agent_sub.setObjectName("sub")
        agent_sub.setWordWrap(True)
        layout.addWidget(agent_sub)

        self.agent_input = QLineEdit()
        self.agent_input.setPlaceholderText("Semi")
        layout.addWidget(self.agent_input)

        layout.addWidget(self._divider())

        # Voice preference
        voice_label = QLabel("Preferred voice:")
        voice_label.setFont(QFont("Arial", 13))
        layout.addWidget(voice_label)

        voice_row = QHBoxLayout()
        self.male_btn = QPushButton("Semi\n(Male, Sim-ee)")
        self.male_btn.setObjectName("voice_btn_selected")
        self.male_btn.clicked.connect(lambda: self._select_voice("male"))

        self.female_btn = QPushButton("AiPA\n(Female, Aye-pa)")
        self.female_btn.setObjectName("voice_btn")
        self.female_btn.clicked.connect(lambda: self._select_voice("female"))

        voice_row.addWidget(self.male_btn)
        voice_row.addWidget(self.female_btn)
        layout.addLayout(voice_row)
        self._selected_voice = "male"

        layout.addWidget(self._divider())

        # Start button
        start_btn = QPushButton("Let's Go!")
        start_btn.setStyleSheet(
            "background-color: #128C7E; color: white; border-radius: 8px;"
            "font-size: 15px; font-weight: bold; padding: 12px 24px;"
        )
        start_btn.clicked.connect(self._finish)
        layout.addWidget(start_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: #E0E0E0; max-height: 1px;")
        return line

    def _select_voice(self, voice: str):
        self._selected_voice = voice
        if voice == "male":
            self.male_btn.setObjectName("voice_btn_selected")
            self.female_btn.setObjectName("voice_btn")
        else:
            self.female_btn.setObjectName("voice_btn_selected")
            self.male_btn.setObjectName("voice_btn")
        # Force style refresh
        self.male_btn.setStyle(self.male_btn.style())
        self.female_btn.setStyle(self.female_btn.style())

    def _finish(self):
        user_name = self.name_input.text().strip() or "Friend"
        raw_agent = self.agent_input.text().strip()

        # Auto-set voice if user typed "aipa" as agent name
        if raw_agent.lower() in ("aipa", "aipa"):
            agent_name = "AiPA"
            voice = "female"
        elif not raw_agent:
            agent_name = "AiPA" if self._selected_voice == "female" else "Semi"
            voice = self._selected_voice
        else:
            agent_name = raw_agent
            voice = self._selected_voice

        self.setup_complete.emit(user_name, agent_name, voice)
        self.accept()
