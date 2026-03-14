"""
search_dialog.py
Simple message search dialog — searches through chat history for keywords.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
    QLabel, QScrollArea, QWidget, QPushButton, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont


class SearchDialog(QDialog):
    def __init__(self, history: list, parent=None):
        super().__init__(parent)
        self.history = history
        self.setWindowTitle("Search Messages")
        self.setMinimumSize(460, 500)
        self.setModal(True)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #FAFAFA; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 8px;
                padding: 8px 12px; font-size: 13px;
            }
            QLabel#result_sender { font-size: 10px; color: #888888; }
            QLabel#result_text { font-size: 12px; color: #222222; }
            QFrame#result_row {
                background-color: #FFFFFF;
                border: 1px solid #E0E0E0;
                border-radius: 6px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Search input
        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search messages...")
        self.search_input.textChanged.connect(self._do_search)

        search_row.addWidget(QLabel("🔍"))
        search_row.addWidget(self.search_input, 1)
        layout.addLayout(search_row)

        # Results count
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #888888; font-size: 11px;")
        layout.addWidget(self.count_label)

        # Results area
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setSpacing(6)
        self.results_layout.addStretch()
        self.results_scroll.setWidget(self.results_container)
        layout.addWidget(self.results_scroll, 1)

        close_btn = QPushButton("Close")
        close_btn.setStyleSheet(
            "background-color: #128C7E; color: white; border-radius: 6px; padding: 6px 16px;"
        )
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        self.search_input.setFocus()

    def _do_search(self, query: str):
        # Clear existing results
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not query.strip():
            self.count_label.setText("")
            return

        q = query.lower()
        matches = [
            entry for entry in self.history
            if q in entry.get("content", "").lower()
        ]

        self.count_label.setText(f"{len(matches)} result(s)")

        for entry in matches:
            role = entry.get("role", "")
            content = entry.get("content", "")
            sender = "You" if role == "user" else "Agent"
            ts = entry.get("timestamp", "")[:16].replace("T", " ")

            frame = QFrame()
            frame.setObjectName("result_row")
            frame_layout = QVBoxLayout(frame)
            frame_layout.setContentsMargins(10, 8, 10, 8)
            frame_layout.setSpacing(2)

            sender_label = QLabel(f"{sender}  •  {ts}")
            sender_label.setObjectName("result_sender")

            # Highlight the match
            highlight = self._highlight(content, query)
            text_label = QLabel(highlight)
            text_label.setObjectName("result_text")
            text_label.setWordWrap(True)
            text_label.setTextFormat(Qt.TextFormat.RichText)

            frame_layout.addWidget(sender_label)
            frame_layout.addWidget(text_label)
            self.results_layout.insertWidget(self.results_layout.count() - 1, frame)

    def _highlight(self, text: str, query: str) -> str:
        """Wrap matching text in a highlight span, truncate long content."""
        MAX_LEN = 200
        if len(text) > MAX_LEN:
            q_lower = query.lower()
            idx = text.lower().find(q_lower)
            if idx >= 0:
                start = max(0, idx - 60)
                end = min(len(text), idx + len(query) + 100)
                text = ("..." if start > 0 else "") + text[start:end] + ("..." if end < len(text) else "")

        import html
        safe_text = html.escape(text)
        safe_query = html.escape(query)
        highlighted = safe_text.replace(
            safe_query,
            f'<span style="background-color: #FFF176;">{safe_query}</span>'
        )
        return highlighted
