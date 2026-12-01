# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de la ventana sin KRunner, fuera de pantalla (QT_QPA_PLATFORM=offscreen)."""

import unittest

import support

QT = support.has_qt()
if QT:
    from dbus.mainloop.glib import DBusGMainLoop

    DBusGMainLoop(set_as_default=True)
    import py_abbr_window as W
    from py_abbr_config import Usage
    from py_abbr_engine import Engine
    from py_abbr_qt.QtCore import QEvent, Qt
    from py_abbr_qt.QtGui import QKeyEvent
    from py_abbr_qt.QtWidgets import QApplication

    APP = QApplication.instance() or QApplication([])


@unittest.skipUnless(QT, "no Qt binding")
class Window(unittest.TestCase):
    def setUp(self):
        self.desk = support.desktop("hello world")
        self.engine = Engine(W.AppConfig(support.CONFIG), Usage(), "test.Abbr", "/test")
        self.engine.cfg.reload_if_changed()
        self.window = W.Launcher(self.engine)
        self.window.popup()

    def tearDown(self):
        self.window.close()

    def type(self, text: str) -> list[str]:
        self.window.line.setText(text)
        self.window.timer.stop()
        self.window.refresh()
        return [r.id.split("\x1f")[0] for r in self.window.results]

    def key(self, key, modifiers=None):
        # (sin Qt.… como valor por omisión: se evalúa aunque falte Qt y se salten las pruebas)
        if modifiers is None:
            modifiers = Qt.KeyboardModifier.NoModifier
        self.window.eventFilter(self.window.line,
                                QKeyEvent(QEvent.Type.KeyPress, key, modifiers))

    def test_no_keyword_needed(self):
        self.assertEqual(self.type("sig")[0], "sig")
        self.assertEqual(self.type("list")[0], "\x1elist")  # the page of all of them

    def test_collapsed_while_empty(self):
        self.assertEqual(self.type(""), [])
        self.assertTrue(self.window.collapsed)
        self.assertTrue(self.window.list.isHidden())
        short = self.window.height()
        self.type("sig")
        self.assertFalse(self.window.collapsed)
        self.assertFalse(self.window.list.isHidden())
        self.assertGreater(self.window.height(), short * 3)
        self.key(Qt.Key.Key_Return)  # still works after growing
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        self.window.popup()  # opens collapsed again
        self.assertTrue(self.window.collapsed)

    def test_enter_on_empty_line_does_nothing(self):
        self.type("")
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.desk.copied, [])
        self.assertTrue(self.window.isVisible())

    def test_icon_follows_the_theme_color(self):
        from py_abbr_qt.QtGui import QColor

        dark, light = W.glyph(22, QColor("black")), W.glyph(22, QColor("white"))
        self.assertFalse(W.app_icon().isNull())
        self.assertNotEqual(dark.toImage(), light.toImage())

    def with_window(self, **values) -> None:
        """Write these [window] values in the test configuration and apply them."""
        text = support.CONFIG.read_text()
        for key, value in values.items():
            literal = ("true" if value else "false") if isinstance(value, bool) else (
                f'"{value}"' if isinstance(value, str) else str(value))
            text = __import__("re").sub(rf"(?m)^{key} = .*?(\s+#.*)?$",
                                        f"{key} = {literal}\\1", text, count=1)
        support.CONFIG.write_text(text)
        W.sync_tray(self.window)

    def test_window_settings_apply_at_once(self):
        original = support.CONFIG.read_text()
        try:
            self.type("si")
            self.with_window(width=900, rows=4, preview=False, font_size=15,
                             color_scheme="dark", tray_icon=False)
            self.assertEqual(self.window.width(), 900)
            self.assertEqual(self.window.list.currentRow(), 0)  # still selected
            self.assertTrue(self.window.preview.isHidden())
            self.assertEqual(self.window.font().pointSizeF(), 15)
            self.assertAlmostEqual(self.window.line.font().pointSizeF(), 19.5)
            rows = (self.window.list.height() - 4) // W.row_height(
                self.window.list.fontMetrics().height())
            self.assertEqual(rows, 4)
            for widget in (self.window, self.window.list, self.window.line,
                           self.window.preview):  # every part, not only the window
                base = widget.palette().color(W.QPalette.ColorRole.Base)
                self.assertLess(base.lightness(), 80, widget)  # dark
        finally:
            support.CONFIG.write_text(original)
            W.sync_tray(self.window)
        self.assertEqual(self.window.width(), 680)
        self.assertFalse(self.window.preview.isHidden())
        self.assertEqual(self.window.palette().color(W.QPalette.ColorRole.Window),
                         W.QApplication.palette().color(W.QPalette.ColorRole.Window))

    def test_focus_loss_can_keep_the_window(self):
        original = support.CONFIG.read_text()
        try:
            self.with_window(hide_on_blur=False)
            self.window.was_active = True
            self.window.changeEvent(QEvent(QEvent.Type.ActivationChange))
            self.assertTrue(self.window.isVisible())
        finally:
            support.CONFIG.write_text(original)
            W.sync_tray(self.window)

    def test_tray_follows_the_setting(self):
        available = W.QSystemTrayIcon.isSystemTrayAvailable
        W.QSystemTrayIcon.isSystemTrayAvailable = staticmethod(lambda: True)
        original = support.CONFIG.read_text()
        try:
            W.sync_tray(self.window)
            self.assertIsNotNone(self.window.tray)
            self.assertIn("tray_icon = true", original)
            support.CONFIG.write_text(original.replace("tray_icon = true", "tray_icon = false"))
            W.sync_tray(self.window)
            self.assertIsNone(self.window.tray)
        finally:
            support.CONFIG.write_text(original)
            W.QSystemTrayIcon.isSystemTrayAvailable = available

    def test_keyword_of_krunner_does_not_matter(self):
        support.CONFIG.write_text(support.CONFIG.read_text().replace('prefix = "ex"',
                                                                     'prefix = ";"'))
        try:
            self.assertEqual(self.type("sig")[0], "sig")
        finally:
            support.CONFIG.write_text(support.CONFIG.read_text().replace('prefix = ";"',
                                                                         'prefix = "ex"'))

    def test_titles_and_preview(self):
        self.type("sig")
        self.assertEqual(W.plain_title(self.window.results[0]), "Best, ⏎ Your Name")
        self.assertEqual(self.window.preview.toPlainText(), "Best,\nYour Name")
        self.type("letter")
        self.assertTrue(self.window.preview.toPlainText().startswith("Template:\nDear {ask"))

    def test_enter_copies_and_hides(self):
        self.type("sig")
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        self.assertFalse(self.window.isVisible())

    def test_arrows_move(self):
        self.type("si")
        self.key(Qt.Key.Key_Down)
        self.assertEqual(self.window.list.currentRow(), 1)
        self.key(Qt.Key.Key_Up)
        self.key(Qt.Key.Key_Up)
        self.assertEqual(self.window.list.currentRow(), 0)

    def test_hints_keep_the_window(self):
        self.desk.clipboard = ""
        self.type("case")
        self.key(Qt.Key.Key_Return)
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.desk.copied, [])

    def test_ctrl_comma_opens_the_settings(self):
        opened = []
        original = W.open_settings
        W.open_settings = lambda key="": opened.append(key)
        try:
            shortcut = next(s for s in self.window.findChildren(W.QShortcut)
                            if s.key().toString() == "Ctrl+,")
            shortcut.activated.emit()
        finally:
            W.open_settings = original
        self.assertEqual(opened, [""])
        self.assertFalse(self.window.isVisible())

    def test_escape_and_template(self):
        self.type("upper")
        self.window.activate(action="template")
        self.assertEqual(self.desk.copied[-1][0], "{input|upper}")
        self.window.popup()
        self.key(Qt.Key.Key_Escape)
        self.assertFalse(self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
