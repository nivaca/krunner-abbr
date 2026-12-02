# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Editar una entrada del historial del portapapeles: su texto y una nota.

Lo abre Alt+E en la ventana, cuando la lista es el historial (`clip …`). La nota sale en
la segunda línea de la entrada y `clip` la busca también, así que una palabra en la nota
sirve de etiqueta. De una imagen solo se cambia la nota.
"""

from py_abbr_qt.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLineEdit,
                                  QPlainTextEdit, QVBoxLayout)

from py_abbr_i18n import tr, translate_widgets


class EntryDialog(QDialog):
    """The text (for a text entry) and the note of an entry."""

    def __init__(self, item: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit the Entry")
        self.resize(560, 360)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlainText(item.get("text") or "")
        # una imagen no tiene texto que cambiar
        self.text_edit.setVisible(item["kind"] == "text")
        if item["kind"] == "text":
            form.addRow("Text:", self.text_edit)
        self.note_edit = QLineEdit(item.get("note") or "",
                                   placeholderText="a note, also found by clip")
        form.addRow("Note:", self.note_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        translate_widgets(self)
        self.setWindowTitle(tr("Edit the Entry"))


def changes(item: dict, text: str, note: str) -> dict:
    """What changed: {"text": …, "note": …}, only the keys that did."""
    out = {}
    if item["kind"] == "text" and text != item["text"] and text.strip():
        out["text"] = text
    if note.strip() != (item.get("note") or ""):
        out["note"] = note.strip()
    return out


def edit_entry(history, item: dict, parent=None) -> bool:
    """Ask, and save in history what changed; whether something did."""
    dialog = EntryDialog(item, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    changed = changes(item, dialog.text_edit.toPlainText(), dialog.note_edit.text())
    # primero el texto: si otra entrada ya lo tenía, se juntan
    if "text" in changed:
        history.set_text(item["id"], changed["text"])
    if "note" in changed:
        history.set_note(item["id"], changed["note"])
    return bool(changed)
