"""
recipes_window.py
Recipes management and editor dialogs.
List view: shows all recipes with mute checkbox, edit (pencil), delete (trash).
Editor: name, code (with Insert), description, how to activate.
"""

import os

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget, QCheckBox, QMessageBox, QLineEdit,
    QTextEdit, QFileDialog, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from recipes import recipe_manager as rm


BUTTON_STYLE = """
    QPushButton {{
        background-color: {bg}; color: {fg};
        border-radius: 6px; font-size: {sz}px;
        padding: {pad};
        {extra}
    }}
    QPushButton:hover {{ background-color: {hover}; }}
"""


class RecipesWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Recipes")
        self.setMinimumSize(500, 500)
        self.setModal(True)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #FAFAFA; }
            QLabel#header { font-size: 16px; font-weight: bold; }
            QLabel#sub { font-size: 11px; color: #666666; }
            QFrame#row { background-color: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 8px; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        # Header row
        header_row = QHBoxLayout()
        header_label = QLabel("Recipes")
        header_label.setObjectName("header")
        add_btn = QPushButton("+ Recipe")
        add_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; border-radius: 6px;"
            "font-size: 13px; font-weight: bold; padding: 6px 14px;"
        )
        add_btn.clicked.connect(self._add_recipe)
        header_row.addWidget(header_label)
        header_row.addStretch()
        header_row.addWidget(add_btn)
        layout.addLayout(header_row)

        # Internal capabilities note
        note = QLabel(
            "Default capabilities (web search, Wikipedia) are built-in and not listed here.\n"
            "Recipes below are Python scripts you've added."
        )
        note.setObjectName("sub")
        note.setWordWrap(True)
        layout.addWidget(note)

        # Mute column header
        col_header = QHBoxLayout()
        col_header.addWidget(QLabel("Mute"), 0)
        col_header.addWidget(QLabel("Recipe Name"), 1)
        col_header.addSpacing(70)
        layout.addLayout(col_header)

        # Scrollable recipe list
        self.list_scroll = QScrollArea()
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setSpacing(6)
        self.list_layout.addStretch()
        self.list_scroll.setWidget(self.list_container)
        layout.addWidget(self.list_scroll, 1)

        self._refresh_list()

    def _refresh_list(self):
        # Clear existing rows (except stretch)
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        recipes = rm.load_recipes()
        if not recipes:
            empty = QLabel("No recipes yet. Click '+ Recipe' to add one.")
            empty.setStyleSheet("color: #888888; font-style: italic; padding: 10px;")
            self.list_layout.insertWidget(0, empty)
            return

        for recipe in recipes:
            row = self._make_row(recipe)
            self.list_layout.insertWidget(self.list_layout.count() - 1, row)

    def _make_row(self, recipe: dict) -> QFrame:
        row = QFrame()
        row.setObjectName("row")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(10, 8, 10, 8)

        # Mute checkbox
        mute_cb = QCheckBox()
        mute_cb.setChecked(recipe.get("muted", False))
        mute_cb.setToolTip("Mute this recipe (temporarily disable)")
        mute_cb.stateChanged.connect(
            lambda state, rid=recipe["id"]: rm.set_muted(rid, state == 2)
        )

        # Recipe name label
        name_label = QLabel(recipe.get("name", "Unnamed"))
        name_label.setFont(QFont("Arial", 12))
        name_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        # Edit button
        edit_btn = QPushButton("✏")
        edit_btn.setToolTip("Edit recipe")
        edit_btn.setFixedSize(32, 32)
        edit_btn.setStyleSheet(
            "background-color: #9E9E9E; color: white; border-radius: 6px; font-size: 14px;"
        )
        if recipe.get("developer_locked"):
            edit_btn.setEnabled(False)
            edit_btn.setToolTip("This recipe is locked by its creator")
        else:
            edit_btn.clicked.connect(
                lambda _, r=recipe: self._edit_recipe(r)
            )

        # Delete button
        del_btn = QPushButton("🗑")
        del_btn.setToolTip("Delete recipe")
        del_btn.setFixedSize(32, 32)
        del_btn.setStyleSheet(
            "background-color: #424242; color: white; border-radius: 6px; font-size: 14px;"
        )
        del_btn.clicked.connect(
            lambda _, r=recipe: self._delete_recipe(r)
        )

        row_layout.addWidget(mute_cb)
        row_layout.addWidget(name_label, 1)
        row_layout.addWidget(edit_btn)
        row_layout.addWidget(del_btn)
        return row

    def _add_recipe(self):
        editor = RecipeEditor(self)
        if editor.exec() == QDialog.DialogCode.Accepted:
            self._refresh_list()

    def _edit_recipe(self, recipe: dict):
        editor = RecipeEditor(self, recipe_id=recipe["id"])
        if editor.exec() == QDialog.DialogCode.Accepted:
            self._refresh_list()

    def _delete_recipe(self, recipe: dict):
        # First confirmation
        reply = QMessageBox.question(
            self, "Delete Recipe",
            f"Are you sure you want to delete '{recipe.get('name', 'this recipe')}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # Second confirmation
        reply2 = QMessageBox.question(
            self, "Confirm Delete",
            "This will permanently remove the recipe and its file. Proceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply2 != QMessageBox.StandardButton.Yes:
            return

        rm.delete_recipe(recipe["id"])
        self._refresh_list()


# ─── Recipe Editor ────────────────────────────────────────────────────────────

class RecipeEditor(QDialog):
    def __init__(self, parent=None, recipe_id: str = None):
        super().__init__(parent)
        self.recipe_id = recipe_id
        self._edit_enabled = recipe_id is None  # New recipes start in edit mode
        self._undo_stack = []
        self._redo_stack = []

        title = "Edit Recipe" if recipe_id else "New Recipe"
        self.setWindowTitle(title)
        self.setMinimumSize(540, 600)
        self.setModal(True)
        self._build_ui()
        if recipe_id:
            self._load_recipe(recipe_id)
            self._set_edit_mode(False)

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #FAFAFA; }
            QLabel#field_label { font-size: 11px; color: #666666; margin-top: 6px; }
            QLineEdit, QTextEdit {
                border: 1px solid #CCCCCC; border-radius: 6px;
                padding: 6px 10px; font-size: 12px; background: #FFFFFF;
            }
            QTextEdit#code_edit { font-family: monospace; font-size: 12px; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 12)
        layout.setSpacing(6)

        # Recipe Name
        layout.addWidget(self._field_label("Recipe Name"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Send Email")
        layout.addWidget(self.name_edit)

        # Insert button + Recipe Code
        insert_row = QHBoxLayout()
        insert_row.addStretch()
        self.insert_btn = QPushButton("Insert")
        self.insert_btn.setStyleSheet(
            "background-color: #9E9E9E; color: white; border-radius: 4px;"
            "font-size: 12px; padding: 4px 10px;"
        )
        self.insert_btn.clicked.connect(self._insert_file)
        insert_row.addWidget(self.insert_btn)
        layout.addLayout(insert_row)

        layout.addWidget(self._field_label("Recipe Code"))
        self.code_edit = QTextEdit()
        self.code_edit.setObjectName("code_edit")
        self.code_edit.setPlaceholderText("#!/usr/bin/env python3\n# Paste or type your Python code here...")
        self.code_edit.setMinimumHeight(180)
        layout.addWidget(self.code_edit)

        # Description
        layout.addWidget(self._field_label("Description"))
        self.desc_edit = QTextEdit()
        self.desc_edit.setPlaceholderText("Describe what this recipe does when executed by the AI Agent...")
        self.desc_edit.setMaximumHeight(80)
        layout.addWidget(self.desc_edit)

        # How to Activate
        layout.addWidget(self._field_label("How to Activate"))
        self.activation_edit = QTextEdit()
        self.activation_edit.setPlaceholderText(
            "e.g. Say or type 'send email' to trigger this recipe..."
        )
        self.activation_edit.setMaximumHeight(60)
        layout.addWidget(self.activation_edit)

        # Toolbar: undo, redo, edit, save, done
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.undo_btn = QPushButton("↩")
        self.undo_btn.setToolTip("Undo")
        self.undo_btn.setFixedSize(36, 36)
        self.undo_btn.setStyleSheet("font-size: 18px; background: transparent; color: #555555;")
        self.undo_btn.clicked.connect(self._undo)

        self.redo_btn = QPushButton("↪")
        self.redo_btn.setToolTip("Redo")
        self.redo_btn.setFixedSize(36, 36)
        self.redo_btn.setStyleSheet("font-size: 18px; background: transparent; color: #555555;")
        self.redo_btn.clicked.connect(self._redo)

        self.edit_btn = QPushButton("✏")
        self.edit_btn.setToolTip("Enable editing")
        self.edit_btn.setFixedSize(36, 36)
        self.edit_btn.setStyleSheet(
            "background-color: #9E9E9E; color: white; border-radius: 6px; font-size: 16px;"
        )
        self.edit_btn.clicked.connect(lambda: self._set_edit_mode(True))

        self.save_btn = QPushButton()
        self.save_btn.setToolTip("Save edits")
        self.save_btn.setFixedSize(36, 36)
        self.save_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; border-radius: 18px; font-size: 18px;"
        )
        self.save_btn.setText("⊕")
        self.save_btn.clicked.connect(self._save_edits)

        self.done_btn = QPushButton("▶")
        self.done_btn.setToolTip("Save all and return")
        self.done_btn.setFixedSize(36, 36)
        self.done_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; border-radius: 6px; font-size: 16px;"
        )
        self.done_btn.clicked.connect(self._save_and_close)

        toolbar.addWidget(self.undo_btn)
        toolbar.addWidget(self.redo_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.save_btn)
        toolbar.addWidget(self.done_btn)
        layout.addLayout(toolbar)

    def _field_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("field_label")
        return label

    def _load_recipe(self, recipe_id: str):
        recipe = rm.get_recipe(recipe_id)
        if not recipe:
            return
        self.name_edit.setText(recipe.get("name", ""))
        self.desc_edit.setPlainText(recipe.get("description", ""))
        self.activation_edit.setPlainText(recipe.get("activation", ""))
        code = rm.get_recipe_code(recipe_id)
        self.code_edit.setPlainText(code)

    def _set_edit_mode(self, enabled: bool):
        self._edit_enabled = enabled
        self.name_edit.setReadOnly(not enabled)
        self.code_edit.setReadOnly(not enabled)
        self.desc_edit.setReadOnly(not enabled)
        self.activation_edit.setReadOnly(not enabled)
        self.insert_btn.setEnabled(enabled)
        self.save_btn.setEnabled(enabled)
        self.undo_btn.setEnabled(enabled)
        self.redo_btn.setEnabled(enabled)

        ro_style = "background-color: #F5F5F5;" if not enabled else ""
        for widget in [self.name_edit, self.code_edit, self.desc_edit, self.activation_edit]:
            widget.setStyleSheet(ro_style)

    def _insert_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Insert Python File", "",
            "Python files (*.py);;Text files (*.txt);;All files (*)"
        )
        if path:
            try:
                with open(path, "r") as f:
                    code = f.read()
                self.code_edit.setPlainText(code)
            except Exception as e:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(self, "Error", f"Could not read file: {e}")

    def _undo(self):
        self.code_edit.undo()

    def _redo(self):
        self.code_edit.redo()

    def _save_edits(self):
        """Save current edits without closing."""
        if not self._validate():
            return
        self._persist()

    def _save_and_close(self):
        """Save and close — the green play/done button."""
        if not self._validate():
            return
        self._persist()
        self.accept()

    def _validate(self) -> bool:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Missing Name", "Please enter a name for this recipe.")
            return False
        if not self.code_edit.toPlainText().strip():
            QMessageBox.warning(self, "Missing Code", "Please enter or insert Python code for this recipe.")
            return False
        return True

    def _persist(self):
        name = self.name_edit.text().strip()
        code = self.code_edit.toPlainText()
        desc = self.desc_edit.toPlainText().strip()
        activation = self.activation_edit.toPlainText().strip()

        if self.recipe_id:
            rm.update_recipe(self.recipe_id, name=name, code=code, description=desc, activation=activation)
        else:
            self.recipe_id = rm.add_recipe(name, code, desc, activation)
