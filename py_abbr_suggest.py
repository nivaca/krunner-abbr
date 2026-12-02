# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Proponer una abreviatura para los ejemplos que trae py-abbr.

Desde el diálogo de configuración (clic derecho en la lista, «Suggest for the
Examples…»): se muestra la abreviatura como TOML, que se puede corregir, con un aviso si
parece tener datos personales, y el navegador abre una incidencia nueva en el repositorio
de py-abbr con ese texto ya puesto. Nada se manda solo: quien la propone la lee en GitHub
y la envía, o no. Sin cuenta de GitHub dentro de py-abbr, ni token.
"""

import re
from urllib.parse import urlencode

from py_abbr_qt.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QPlainTextEdit,
                                  QVBoxLayout)

from py_abbr_i18n import tr, translate_widgets

NEW_ISSUE = "https://github.com/nivaca/py-abbr/issues/new"
MAX_URL = 7000  # GitHub (and browsers) refuse much longer addresses
# lo que suele ser personal: un correo, un teléfono, una dirección web propia
PERSONAL = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "an email address"),
    (re.compile(r"\+?\d[\d \-().]{6,}\d"), "a phone number or a long number"),
]


def personal_hints(text: str) -> list[str]:
    """What in text looks personal ("an email address: ana@…"), a line each."""
    hints = []
    for pattern, what in PERSONAL:
        for m in pattern.finditer(text):
            hints.append(f"{tr(what)}: {m.group(0)}")
    return hints


def issue_body(toml: str) -> str:
    return ("An abbreviation for the bundled examples (`abbreviations.toml`):\n\n"
            f"```toml\n{toml.strip()}\n```\n\n"
            "Why it is useful, or what to change:\n")


def issue_url(key: str, toml: str) -> tuple[str, bool]:
    """The address of a new issue with the suggestion, and whether the text fits in it
    (when not, the body asks to paste it, and the caller copies it)."""
    title = f"Example: {key}"
    url = f"{NEW_ISSUE}?{urlencode({'title': title, 'body': issue_body(toml)})}"
    if len(url) <= MAX_URL:
        return url, True
    body = ("An abbreviation for the bundled examples. It was too long for the address: "
            "paste it here (it is on the clipboard).\n")
    return f"{NEW_ISSUE}?{urlencode({'title': title, 'body': body})}", False


class SuggestDialog(QDialog):
    """The TOML of the abbreviation, to look at and correct before it goes to GitHub."""

    def __init__(self, key: str, toml: str, parent=None):
        super().__init__(parent)
        self.key = key
        self.resize(620, 420)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "This abbreviation can go to the examples that py-abbr brings, for everyone. "
            "Your browser will open a new issue on GitHub with the text below; nothing is "
            "sent until you submit it there. Remove anything personal first.",
            wordWrap=True)
        layout.addWidget(intro)
        self.edit = QPlainTextEdit()
        self.edit.setPlainText(toml.strip() + "\n")
        layout.addWidget(self.edit, 1)
        self.warning = QLabel(wordWrap=True)
        self.warning.setStyleSheet("color: #c0392b")
        layout.addWidget(self.warning)
        self.edit.textChanged.connect(self.check)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.open_btn = buttons.addButton("Open on GitHub",
                                          QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        translate_widgets(self)
        self.setWindowTitle(tr("Suggest for the Examples"))
        self.check()

    def check(self) -> None:
        """Warn about what looks personal (it does not stop it: it may be meant)."""
        hints = personal_hints(self.edit.toPlainText())
        self.warning.setText(tr("Is this personal? {}").format("; ".join(hints))
                             if hints else "")
        self.warning.setVisible(bool(hints))
        self.open_btn.setEnabled(bool(self.edit.toPlainText().strip()))

    def text(self) -> str:
        return self.edit.toPlainText()


def suggest(key: str, toml: str, parent=None, open_url=None, set_clipboard=None) -> bool:
    """Show the dialog, then open the new issue; whether the browser was asked."""
    if open_url is None or set_clipboard is None:
        from py_abbr_desktop import open_url as default_open, set_clipboard as default_set
        open_url, set_clipboard = open_url or default_open, set_clipboard or default_set
    dialog = SuggestDialog(key, toml, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    url, fits = issue_url(key, dialog.text())
    if not fits:
        set_clipboard(dialog.text())
    open_url(url)
    return True
