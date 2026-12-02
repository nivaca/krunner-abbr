"""Los primeros pasos: un diálogo pequeño la primera vez que se abre la ventana.

Ofrece las tres cosas que casi todos hacen después de instalar el programa: una
combinación de teclas global para la ventana, arrancar con la sesión y, en Plasma, que
py-abbr guarde el historial del portapapeles en lugar de Klipper. Sale una sola vez (la
marca queda en ~/.local/state/py-abbr), y no les sale a quienes ya usaban py-abbr:
para verlo de nuevo, `py-abbr app --welcome` o el menú del icono.
"""

from py_abbr_qt.QtGui import QIcon, QKeySequence
from py_abbr_qt.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QKeySequenceEdit, QLabel,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from py_abbr_config import STATE_DIR, USAGE_FILE
from py_abbr_i18n import tr, translate_widgets

DEFAULT_KEY = 0x10000000 | 0x08000000 | 0x20  # Meta+Alt+Space (Qt META | ALT | Key_Space)
SHOWN = STATE_DIR / "welcome-shown"  # once shown (or skipped), never again by itself


def first_start() -> bool:
    """Whether the guide is due: never shown, and py-abbr never used before."""
    return not SHOWN.exists() and not USAGE_FILE.exists()


def mark_shown() -> None:
    SHOWN.parent.mkdir(parents=True, exist_ok=True)
    SHOWN.touch()


def hint(html: str) -> QLabel:
    label = QLabel(html, wordWrap=True)
    label.setEnabled(False)  # gris, como las notas del diálogo de configuración
    return label


class WelcomeDialog(QDialog):
    """Shortcut, autostart and the clipboard history, applied with Done."""

    def __init__(self, parent=None):
        from py_abbr_klipper import session_plasma, shortcut_of

        super().__init__(parent)
        self.setWindowTitle("Welcome to py-abbr")
        self.setWindowIcon(QIcon.fromTheme("io.github.nivaca.AbbrApp"))
        self.plasma = session_plasma()
        layout = QVBoxLayout(self)
        intro = QLabel(
            "<p>py-abbr expands abbreviations. In its window, write the name of one "
            "(try <code>isod</code>, today's date) and press Enter: the result is copied. "
            "Ctrl+Enter pastes it where you were writing.</p>"
            "<p>Write <code>help</code> in the window for everything else. Three things "
            "to set now, if you want:</p>", wordWrap=True)
        layout.addWidget(intro)
        form = QFormLayout()
        layout.addLayout(form)

        # 1. la combinación de teclas (solo en Plasma: fuera, una nota con la orden)
        self.key_edit = QKeySequenceEdit()
        if hasattr(self.key_edit, "setMaximumSequenceLength"):  # Qt 6.5
            self.key_edit.setMaximumSequenceLength(1)
        self.loaded_key = 0
        if self.plasma is not None:
            try:
                self.loaded_key = shortcut_of(self.plasma, clip=False)
            except Exception:  # kglobalaccel no contesta
                self.plasma = None
        if self.loaded_key:
            self.key_edit.setKeySequence(QKeySequence(self.loaded_key))
        elif self.plasma is not None:  # sin atajo aún: el de siempre, que Done pone
            self.key_edit.setKeySequence(QKeySequence(DEFAULT_KEY))
        key_box = QWidget()
        key_layout = QVBoxLayout(key_box)
        key_layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        clear = QPushButton(QIcon.fromTheme("edit-clear"), "Clear")
        clear.clicked.connect(self.key_edit.clear)
        row.addWidget(self.key_edit, 1)
        row.addWidget(clear)
        key_layout.addLayout(row)
        if self.plasma is None:
            for widget in (self.key_edit, clear):
                widget.setEnabled(False)
            key_layout.addWidget(hint(
                "Outside Plasma, give the command <code>py-abbr app</code> a shortcut in the "
                "keyboard settings of your desktop."))
        else:
            key_layout.addWidget(hint("Press the keys that will open the window."))
        form.addRow("Shortcut:", key_box)

        # 2. arrancar con la sesión (lo necesita el historial del portapapeles)
        self.autostart_check = QCheckBox("Start py-abbr with the session")
        self.autostart_check.setChecked(True)
        form.addRow("Start:", self.autostart_check)

        # 3. el historial: solo en Plasma, y mientras Klipper siga guardándolo
        self.klipper_check = QCheckBox("Keep the clipboard history in py-abbr, in place of "
                                       "Klipper (Meta+V opens it)")
        try:
            self.offer_klipper = self.plasma is not None and self.plasma.klipper_running()
        except Exception:  # D-Bus
            self.offer_klipper = False
        if self.offer_klipper:
            form.addRow("Clipboard:", self.klipper_check)

        buttons = QDialogButtonBox()
        buttons.addButton("Done", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Skip", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        translate_widgets(self)  # lo escrito en inglés, en el idioma en uso
        self.setWindowTitle(tr("Welcome to py-abbr"))

    def key(self) -> int:
        sequence = self.key_edit.keySequence()
        return sequence[0].toCombined() if sequence.count() else 0

    def apply(self) -> list[str]:
        """Do what was chosen; what went wrong, a line each."""
        from py_abbr_app import autostart_enabled, set_autostart
        from py_abbr_klipper import replace_klipper, set_shortcut

        problems = []
        if self.plasma is not None and self.key() != self.loaded_key:
            try:
                others = set_shortcut(self.plasma, False, self.key())
                if others:
                    problems.append(tr(
                        "{} is already used by {}. Choose another key, or free it in System "
                        "Settings, Shortcuts.").format(self.key_edit.keySequence().toString(
                            QKeySequence.SequenceFormat.NativeText), ", ".join(others)))
            except Exception as e:  # D-Bus
                problems.append(str(e))
        try:
            if self.autostart_check.isChecked() != autostart_enabled():
                set_autostart(self.autostart_check.isChecked())
        except OSError as e:
            problems.append(str(e))
        if self.offer_klipper and self.klipper_check.isChecked():
            try:
                # sus pasos ya arrancan con la sesión, aunque se haya quitado la marca
                replace_klipper(self.plasma, set_autostart)
            except Exception as e:
                problems.append(str(e))
        return problems


def show_welcome(parent=None) -> None:
    """The guide, modal; Done applies it. Shown or skipped, it is not shown again."""
    dialog = WelcomeDialog(parent)
    mark_shown()
    if dialog.exec() == QDialog.DialogCode.Accepted:
        problems = dialog.apply()
        if problems:
            QMessageBox.warning(parent, tr("Welcome to py-abbr"), "\n\n".join(problems))
