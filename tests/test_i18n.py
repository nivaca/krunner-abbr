# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de la interfaz en español: que la tabla esté completa y sin erratas."""

import ast
import os
import re
import unittest

import support
import py_abbr_i18n as i18n
from py_abbr_filters import FILTERS

QT = support.has_qt()
if QT:
    from py_abbr_qt.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication,
                                      QComboBox, QFontComboBox, QLabel, QLineEdit,
                                      QTabWidget, QWidget)

    APP = QApplication.instance() or QApplication([])


def source_strings() -> set[str]:
    """Every string constant of the program, with the parts that Python joins."""
    found = set()
    for path in support.ROOT.glob("py_abbr*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found.add(node.value)
    return found


def shown_texts(root) -> set[str]:
    """The texts that the dialog shows: labels, buttons, tabs, fields, lists of choices."""
    texts = set()
    for widget in [root, *root.findChildren(QWidget)]:
        if isinstance(widget, QLabel):
            texts.add(widget.text())
        elif isinstance(widget, QAbstractButton):
            texts.add(widget.text())
            menu = getattr(widget, "menu", None)  # only push and tool buttons have one
            if callable(menu) and menu() is not None:
                texts.update(a.text() for a in menu().actions())
        elif isinstance(widget, QLineEdit):
            texts.add(widget.placeholderText())
        elif isinstance(widget, QTabWidget):
            texts.update(widget.tabText(i) for i in range(widget.count()))
        elif isinstance(widget, QComboBox) and not isinstance(widget, QFontComboBox):
            texts.update(widget.itemText(i) for i in range(widget.count()))  # (not the fonts)
        if isinstance(widget, QAbstractSpinBox):
            texts.update((widget.specialValueText(), getattr(widget, "suffix", str)()))
        texts.add(widget.toolTip())
    # (the standard buttons, "&Apply"…, are Qt's own: its translations do them)
    return {t for t in texts if re.search(r"[A-Za-z]{3}", t or "") and not t.startswith("&")}


# texts that are the same in both languages: names, keys, examples, data
# (Apply, Cancel and Press shortcut are Qt's own, translated by Qt's translations)
SAME = re.compile(r"^(KRunner|Breeze( Dark)?|Nord|Doom .+|English|Español|General|fcitx5:|Sepia|Alias:|"
                  r"Apply|Cancel|OK|Press shortcut|edit-paste|"
                  r"Error.*|(Ctrl|Alt|Shift)\+.*|Return|.*\(\d+\)|In KRunner, type:.*|"
                  r"\* .*|<b>.*|\|.*|\{.*|Markdown.*|HTML.*|Icon:)$")


class Table(unittest.TestCase):
    def test_every_entry_is_a_text_of_the_program(self):
        known = source_strings() | {spec[3] for spec in FILTERS.values()}
        for english in i18n.ES:
            self.assertIn(english, known, f"not in the program: {english!r}")

    def test_placeholders_kept(self):
        for english, spanish in i18n.ES.items():
            self.assertEqual(english.count("{}"), spanish.count("{}"), english)
            self.assertEqual(english.count("<code>"), spanish.count("<code>"), english)


class Choice(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_auto_follows_the_system(self):
        saved = {k: os.environ.get(k) for k in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")}
        try:
            for k in saved:
                os.environ.pop(k, None)
            os.environ["LANG"] = "es_CO.UTF-8"
            self.assertEqual(i18n.set_language("auto"), "es")
            os.environ["LANGUAGE"] = "en_US"
            self.assertEqual(i18n.set_language("auto"), "en")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_tr(self):
        i18n.set_language("es")
        self.assertEqual(i18n.tr("Copied “{}”").format("sig"), "Copiado «sig»")
        self.assertEqual(i18n.tr("not in the table"), "not in the table")
        i18n.set_language("en")
        self.assertEqual(i18n.tr("Copied “{}”"), "Copied “{}”")

    def test_results_in_spanish(self):
        support.desktop("hello")
        from py_abbr_config import Usage
        from py_abbr_engine import Engine

        cfg = support.config()
        engine = Engine(cfg, Usage(), "a", "/a")
        i18n.set_language("es")
        case = engine.match("ex case ab")[0]
        self.assertEqual(case.props["category"], "Mayúsculas y minúsculas")
        self.assertIn("MAYÚSCULAS", case.props["subtext"])
        builtin = next(r for r in engine.match("ex settings") if r.id == "\x1esettings")
        self.assertEqual(builtin.title, "Configuración de py-abbr")


@unittest.skipUnless(QT, "no Qt binding")
class Dialogs(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_settings_dialog_is_all_in_spanish(self):
        import py_abbr_settings as settings

        english = shown_texts(settings.SettingsDialog())
        i18n.set_language("es")
        dialog = settings.SettingsDialog()
        spanish = shown_texts(dialog)
        missing = sorted(t for t in english & spanish if not SAME.match(t)
                         and i18n.ES.get(t, t) == t)
        self.assertEqual(missing, [])
        self.assertEqual(dialog.windowTitle(), "Configuración de py-abbr")

    def test_window_in_spanish(self):
        from dbus.mainloop.glib import DBusGMainLoop

        DBusGMainLoop(set_as_default=True)
        import py_abbr_window as W
        from py_abbr_config import Usage
        from py_abbr_engine import Engine

        support.desktop("hello")
        text = support.CONFIG.read_text()
        self.assertIn('language = "auto"', text)
        support.CONFIG.write_text(text.replace('language = "auto"', 'language = "es"', 1))
        try:
            engine = Engine(W.AppConfig(support.CONFIG), Usage(), "a", "/a")
            engine.cfg.reload_if_changed()
            i18n.install_qt_translations(APP)  # as the app does: Qt would say "Retorno"
            window = W.Launcher(engine)
            window.popup()
            self.assertTrue(window.line.placeholderText().startswith("Abreviatura"))
            self.assertIn("Intro copia", window.hint.text())
            self.assertIn("Ctrl+Intro pega", window.hint.text())
            window.all_keys = True  # F1
            window.show_keys()
            self.assertIn("Esc cierra", window.hint.text())
            window.close()
        finally:
            support.CONFIG.write_text(text)


if __name__ == "__main__":
    unittest.main()
