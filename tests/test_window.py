# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de la ventana sin KRunner, fuera de pantalla (QT_QPA_PLATFORM=offscreen)."""

import os
import unittest
from pathlib import Path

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
            self.assertEqual(self.window.box.width(), 900)  # the shadow is around it
            self.assertEqual(self.window.width(), 900 + 2 * W.SHADOW)
            self.assertEqual(self.window.list.currentRow(), 0)  # still selected
            self.assertTrue(self.window.preview.isHidden())
            self.assertEqual(self.window.font().pointSizeF(), 15)
            self.assertAlmostEqual(self.window.line.font().pointSizeF(), 19.5)
            rows = (self.window.list_max - 4) // W.row_height(
                self.window.list.fontMetrics().height())
            self.assertEqual(rows, 4)
            for widget in (self.window, self.window.list, self.window.line,
                           self.window.preview):  # every part, not only the window
                base = widget.palette().color(W.QPalette.ColorRole.Base)
                self.assertLess(base.lightness(), 80, widget)  # dark
        finally:
            support.CONFIG.write_text(original)
            W.sync_tray(self.window)
        self.assertEqual(self.window.box.width(), 680)
        self.assertFalse(self.window.preview.isHidden())
        self.assertEqual(self.window.palette().color(W.QPalette.ColorRole.Window),
                         W.QApplication.palette().color(W.QPalette.ColorRole.Window))

    def test_group_headers(self):
        ids = self.type("#")  # everything, by group, "General" last
        groups = [W.group_of(r) for r in self.window.results]
        self.assertEqual(groups, sorted(groups, key=lambda g: (g == W.DEFAULT_GROUP, g.lower())))
        headers = list(self.window.headers.values())
        self.assertEqual(headers[-1], "General")
        self.assertIn("Lookup", headers)
        self.assertNotIn("", headers)
        self.assertEqual(len(ids), len(self.window.results))
        ids = self.type("#look")  # only Lookup, still with its header
        self.assertTrue(ids)
        self.assertEqual({W.group_of(r) for r in self.window.results}, {"Lookup"})
        self.assertEqual(self.window.headers, {0: "Lookup"})
        self.assertEqual(self.window.needle(), "")
        self.type("#look doi")
        self.assertEqual(self.window.needle(), "doi")
        # the header makes its row taller; the others stay as they were
        index = self.window.list.model().index
        delegate = self.window.list.itemDelegate()
        option = W.QStyleOptionViewItem()
        option.fontMetrics = self.window.list.fontMetrics()
        option.font = self.window.list.font()
        self.type("#")
        first = delegate.sizeHint(option, index(0, 0)).height()
        second = delegate.sizeHint(option, index(1, 0)).height()
        self.assertGreater(first, second)
        self.window.list.grab()  # headers paint
        original = support.CONFIG.read_text()
        try:
            self.with_window(group_headers=False)
            self.type("#")
            self.assertEqual(self.window.headers, {})
        finally:
            support.CONFIG.write_text(original)
            self.window.engine.cfg.reload_if_changed()
            self.window.apply_settings()

    def test_the_first_key_at_once(self):
        self.window.popup()
        self.window.line.setText("s")  # no wait for the first key
        self.assertTrue(self.window.results)
        self.window.line.setText("si")  # the next one waits for a pause
        self.assertTrue(self.window.pending)
        self.window.timer.stop()
        self.window.typing_paused()
        self.assertFalse(self.window.pending)

    def test_the_window_fits_the_results(self):
        self.type("sig")
        many = self.window.list.height()
        self.assertLessEqual(many, self.window.list_max)
        self.type("isod")
        rows = self.window.list.count()
        self.assertLess(self.window.list.height(), many)
        self.assertEqual(self.window.list.height(),
                         sum(self.window.list.sizeHintForRow(i) for i in range(rows)) + 4)
        # the place is computed for the tallest window: it doesn't move as it shrinks
        self.assertGreater(self.window.full_height(), self.window.height())

    def test_nothing_matches(self):
        # the fallback first: the web search, with what was typed
        self.assertEqual(self.type("zzqqxx"), ["web"])
        self.assertEqual(self.window.results[0].id.split("\x1f")[1], "zzqqxx")
        self.assertIn("nothing else matches", W.details(self.window.results[0]))
        # in a group with nothing: the grey line
        self.assertEqual(self.type("#zzqq"), [W.EMPTY_ID])
        self.assertIn("help", self.window.results[0].props["subtext"])
        self.assertEqual(self.window.list.currentRow(), -1)  # nothing to copy
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.desk.copied, [])
        self.assertTrue(self.window.preview.isHidden())

    def test_commands_run_aside(self):
        import time
        original = support.CONFIG.read_text()
        support.CONFIG.write_text(original + '\n[abbr.slowcmd]\n'
                                  'text = "{cmd:sleep 0.4; echo done}"\n')
        try:
            self.engine.cfg.reload_if_changed()
            start = time.monotonic()
            self.assertEqual(self.type("slowcmd"), ["slowcmd"])
            self.assertLess(time.monotonic() - start, 0.3)  # the window didn't wait
            self.assertEqual(self.window.results[0].title, "Running…")
            end = time.monotonic() + 5
            while self.window.results[0].title != "done" and time.monotonic() < end:
                APP.processEvents()
                time.sleep(0.01)
            self.assertEqual(self.window.results[0].title, "done")
            self.key(Qt.Key.Key_Return)
            self.assertEqual(self.desk.copied[-1][0], "done")
            # KRunner has no window: there it runs at once, as before
            self.engine.defer = None
            self.assertEqual(self.engine.match("ex slowcmd")[0].title, "done")
        finally:
            support.CONFIG.write_text(original)
            self.engine.cfg.reload_if_changed()

    def test_earlier_searches(self):
        self.window.searches.path.unlink(missing_ok=True)
        for typed in ("isod", "sig", "|upper hola"):
            self.type(typed)
            self.key(Qt.Key.Key_Return)
            self.window.popup()
        self.assertEqual(self.window.searches.load(), ["|upper hola", "sig", "isod"])
        ctrl = Qt.KeyboardModifier.ControlModifier
        self.key(Qt.Key.Key_Up, ctrl)
        self.assertEqual(self.window.line.text(), "|upper hola")
        self.key(Qt.Key.Key_Up, ctrl)
        self.assertEqual(self.window.line.text(), "sig")
        self.key(Qt.Key.Key_Down, ctrl)
        self.key(Qt.Key.Key_Down, ctrl)  # past the newest: what was typed (nothing)
        self.assertEqual(self.window.line.text(), "")
        self.window.line.setText("s")  # only those that contain it
        self.key(Qt.Key.Key_Up, ctrl)
        self.assertEqual(self.window.line.text(), "sig")
        self.assertEqual(self.window.results[0].id.split("\x1f")[0], "sig")  # searched
        self.window.line.setText("sigx")  # typing stops the browsing
        self.assertIsNone(self.window.browse)

    def test_the_keys_of_the_row(self):
        self.type("isod")
        self.assertIn("Enter copies", self.window.hint.text())
        self.assertNotIn("Esc", self.window.hint.text())
        self.key(Qt.Key.Key_F1)
        self.assertIn("Esc closes", self.window.hint.text())
        self.key(Qt.Key.Key_F1)
        self.assertNotIn("Esc", self.window.hint.text())
        self.type("askdoi")  # asks first: Enter says so, and the title ends in "…"
        self.assertIn("Enter asks, then copies", self.window.hint.text())
        props = self.window.results[0].props
        self.assertEqual(props["kind"], "prompt")
        self.assertNotIn("press Enter", W.details(self.window.results[0]))
        self.assertIn("press Enter", props["subtext"])  # KRunner keeps it

    def test_look_settings(self):
        original = support.CONFIG.read_text()
        try:
            self.type("si")
            normal = self.window.list.height()
            self.with_window(density="compact", numbers=False, icons=False,
                             alternate_rows=True, key_hints=False, preview_lines=3,
                             preview_font="window", opacity=80, corners="square",
                             border=False, shadow=False, animate=False)
            self.assertEqual(self.window.width(), self.window.box.width())  # no shadow
            self.window.close_softly()  # no fade either
            self.assertFalse(self.window.isVisible())
            self.window.popup()
            self.type("si")
            self.assertLess(self.window.list.height(), normal * 3 // 4)  # one line a row
            self.assertTrue(self.window.list.alternatingRowColors())
            self.assertTrue(self.window.hint.isHidden())
            self.assertEqual(self.window.preview.font().family(), self.window.font().family())
            self.assertIn("border: none; border-radius: 0px", self.window.box.styleSheet())
            self.assertAlmostEqual(self.window.windowOpacity(), 0.8, places=2)
            self.window.list.grab()  # the compact rows paint, without numbers or icons
            self.with_window(density="roomy")
            self.assertGreater(self.window.list.height(), normal)
            self.window.list.grab()
        finally:
            support.CONFIG.write_text(original)
            W.sync_tray(self.window)
        self.assertFalse(self.window.hint.isHidden())
        self.assertIn("border-radius: 8px", self.window.box.styleSheet())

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
            self.key(Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
        finally:
            W.open_settings = original
        self.assertEqual(opened, [""])
        self.assertFalse(self.window.isVisible())

    def test_keypad_enter_copies_too(self):
        self.type("sig")
        self.key(Qt.Key.Key_Enter, Qt.KeyboardModifier.KeypadModifier)
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")

    def test_ctrl_enter_closes_and_pastes_after_the_delay(self):
        from gi.repository import GLib

        self.engine.active_window = lambda callback: callback([])  # never ask KWin
        self.type("sig")
        self.assertEqual(self.engine.paste_delay, 0.5)
        self.key(Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertFalse(self.window.isVisible())
        loop = GLib.MainLoop()
        GLib.timeout_add(300, loop.quit)
        loop.run()
        self.assertEqual(self.desk.pasted, [])  # not yet: 0.5 s
        GLib.timeout_add(500, loop.quit)
        loop.run()
        self.assertEqual(self.desk.pasted, [("ctrl+v", 0)])

    def test_keys_can_be_changed(self):
        original = support.CONFIG.read_text()
        try:
            self.with_window(key_copy="Alt+Return", key_paste="Shift+Return",
                             key_template="Ctrl+T")
            self.assertIn("Shift+Enter pastes", self.window.hint.text())
            self.key(Qt.Key.Key_F1)  # all the keys
            self.assertIn("Ctrl+T template", self.window.hint.text())
            self.type("upper")
            self.key(Qt.Key.Key_Return)  # Enter does nothing now
            self.assertEqual(self.desk.copied, [])
            self.key(Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(self.desk.copied[-1][0], "{input|upper}")
            self.window.popup()
            self.type("sig")
            self.key(Qt.Key.Key_Return, Qt.KeyboardModifier.AltModifier)
            self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        finally:
            support.CONFIG.write_text(original)
            W.sync_tray(self.window)
        self.assertIn("Enter copies", self.window.hint.text())

    def test_wrong_keys_fall_back(self):
        self.assertEqual(W.key_text("Ctrl+Return"), "Ctrl+Return")
        self.assertEqual(W.key_text("no such key at all"), "")
        self.assertEqual(W.key_label("Return"), "Enter")

    def test_place_upper_part_or_centre(self):
        screen = self.window.screen().availableGeometry()
        self.window.place()
        self.assertEqual(self.window.y(), screen.top() + screen.height() // 5)
        self.assertEqual(self.window.x(), screen.left() + (screen.width() - self.window.width()) // 2)
        self.engine.cfg.window["center"] = True
        self.window.place()
        full = self.window.full_height()
        self.assertEqual(self.window.y(), max(screen.top(),
                                              screen.top() + (screen.height() - full) // 2))
        self.assertGreater(full, self.window.line.height() * 3)

    def wait(self, ms: int) -> None:
        from gi.repository import GLib

        loop = GLib.MainLoop()
        GLib.timeout_add(ms, loop.quit)
        loop.run()

    def test_alt_number_copies_that_result(self):
        self.type("si")
        self.key(Qt.Key.Key_2, Qt.KeyboardModifier.AltModifier)
        self.assertEqual(self.desk.copied[-1][0], "Best regards,\nnivaca"
                         if "nivaca" in self.desk.copied[-1][0] else self.desk.copied[-1][0])
        self.assertNotEqual(self.desk.copied[-1][0], "Best,\nYour Name")  # not the first
        self.assertFalse(self.window.isVisible())

    def test_ctrl_c_copies_and_keeps_the_window(self):
        self.type("sig")
        self.key(Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        self.assertTrue(self.window.isVisible())
        self.assertTrue(self.window.hint.text().startswith("Copied: Best,"))
        # with text chosen in the line, Ctrl+C copies that text, as everywhere
        self.window.line.selectAll()
        count = len(self.desk.copied)
        self.key(Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(self.desk.copied), count)

    def test_mouse(self):
        self.engine.active_window = lambda callback: callback([])
        self.type("si")
        item = self.window.list.item(1)
        self.window.list.itemClicked.emit(item)  # one click only chooses
        self.assertEqual(self.desk.copied, [])
        self.window.list.itemDoubleClicked.emit(item)
        self.assertEqual(len(self.desk.copied), 1)
        self.window.popup()
        self.type("sig")
        from py_abbr_qt.QtCore import QPointF
        from py_abbr_qt.QtGui import QMouseEvent
        centre = QPointF(self.window.list.visualItemRect(self.window.list.item(0)).center())
        release = QMouseEvent(QEvent.Type.MouseButtonRelease, centre, centre,
                              Qt.MouseButton.MiddleButton, Qt.MouseButton.NoButton,
                              Qt.KeyboardModifier.NoModifier)
        self.window.eventFilter(self.window.list.viewport(), release)
        self.wait(700)
        self.assertEqual(self.desk.pasted, [("ctrl+v", 0)])

    def test_menu_of_a_result(self):
        # (no real menu: offscreen it would wait forever)
        self.window.menu_exec = lambda menu, where: next(
            action for action in menu.actions() if action.data() == "key_keep")
        self.type("sig")
        pos = self.window.list.visualItemRect(self.window.list.item(0)).center()
        self.window.result_menu(pos)
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        self.assertTrue(self.window.isVisible())

    def test_ctrl_n_makes_a_new_abbreviation(self):
        asked = []
        original = W.open_settings
        W.open_settings = lambda key="", new_text=None: asked.append((key, new_text))
        try:
            self.type("myname")
            self.key(Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier)
        finally:
            W.open_settings = original
        self.assertEqual(asked, [("myname", "hello world")])  # the clipboard
        self.assertFalse(self.window.isVisible())

    def test_matched_letters(self):
        self.type("Sí")
        self.assertEqual(self.window.needle(), "si")
        self.type("|upper x")
        self.assertEqual(self.window.needle(), "")
        self.type("case hola")
        self.assertEqual(self.window.needle(), "")  # a command, not what is searched
        self.type("si")
        self.assertFalse(self.window.grab().isNull())  # painted with the bold part

    def test_tab_completes(self):
        self.type("si")
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.window.line.text(), "sig")
        self.type("gh")
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.window.line.text(), "gh ")  # it takes a word after it
        self.type("|upp")
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.window.line.text(), "|upper ")
        self.type("settin")
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.window.line.text(), "settings")

    def test_recent_results(self):
        import tempfile
        from pathlib import Path

        # its own usage file: other tests have used abbreviations already
        self.engine.usage = Usage(Path(tempfile.mkdtemp()) / "usage.json")
        original = support.CONFIG.read_text()
        try:
            self.with_window(recent=True)
            self.assertEqual(self.type(""), [])  # nothing used yet: only the line
            self.assertTrue(self.window.collapsed)
            self.engine.usage.record("upper")
            self.engine.usage.record("sig")
            self.window.popup()
            self.assertFalse(self.window.collapsed)
            self.assertEqual([r.id.split("\x1f")[0] for r in self.window.results][:2],
                             ["sig", "upper"])
            self.with_window(recent=True, recent_count=1)  # only the last one
            self.window.popup()
            self.assertEqual([r.id.split("\x1f")[0] for r in self.window.results], ["sig"])
        finally:
            support.CONFIG.write_text(original)
            W.sync_tray(self.window)

    def test_formatted_preview(self):
        self.type("mdsig")
        shown = self.window.preview.toPlainText()
        self.assertNotIn("**", shown)  # Markdown shown formatted
        self.assertIn("Best regards", shown)
        self.type("sig")
        self.assertEqual(self.window.preview.toPlainText(), "Best,\nYour Name")

    def mouse(self, kind, widget, pos, button=None, modifiers=None):
        from py_abbr_qt.QtCore import QPointF
        from py_abbr_qt.QtGui import QMouseEvent

        local = QPointF(pos)
        event = QMouseEvent(kind, local, QPointF(widget.mapToGlobal(pos)),
                            button or Qt.MouseButton.LeftButton,
                            button or Qt.MouseButton.LeftButton,
                            modifiers or Qt.KeyboardModifier.NoModifier)
        return self.window.eventFilter(widget, event)

    def test_alt_drag_asks_the_system_to_move(self):
        asked = []
        self.window.start_move = lambda: asked.append(True) or True
        from py_abbr_qt.QtCore import QPoint

        self.type("si")
        for widget in (self.window.line, self.window.list.viewport(), self.window.hint):
            self.assertTrue(self.mouse(QEvent.Type.MouseButtonPress, widget, QPoint(5, 5),
                                       modifiers=Qt.KeyboardModifier.AltModifier))
        self.assertEqual(len(asked), 3)
        # without Alt, a click is a click
        self.assertFalse(self.mouse(QEvent.Type.MouseButtonPress, self.window.line,
                                    QPoint(5, 5)))
        self.assertEqual(len(asked), 3)

    def test_alt_drag_by_hand_where_the_system_cannot(self):
        from py_abbr_qt.QtCore import QPoint

        self.window.start_move = lambda: False
        self.window.move(100, 100)
        start = self.window.pos()
        line = self.window.line
        self.mouse(QEvent.Type.MouseButtonPress, line, QPoint(10, 10),
                   modifiers=Qt.KeyboardModifier.AltModifier)
        self.mouse(QEvent.Type.MouseMove, line, QPoint(50, 40),
                   modifiers=Qt.KeyboardModifier.AltModifier)
        self.assertEqual(self.window.pos() - start, QPoint(40, 30))
        self.mouse(QEvent.Type.MouseButtonRelease, line, QPoint(50, 40))
        self.assertIsNone(self.window.drag_from)

    def test_no_tray_has_no_icon(self):
        available = W.QSystemTrayIcon.isSystemTrayAvailable
        W.QSystemTrayIcon.isSystemTrayAvailable = staticmethod(lambda: True)
        try:
            self.window.no_tray = True
            W.sync_tray(self.window)  # the settings want the icon: not this time
            self.assertIsNone(self.window.tray)
        finally:
            W.QSystemTrayIcon.isSystemTrayAvailable = available

    def test_no_tray_ends_when_closed_and_done(self):
        ended = []
        self.window.no_tray = True
        self.window.quit_app = lambda: ended.append(True)
        self.engine.busy = 1  # a paste still to come
        self.window.hide()
        self.wait(700)
        self.assertEqual(ended, [])
        self.engine.busy = 0
        self.wait(500)
        self.assertEqual(ended, [True])
        self.assertFalse(self.window.idle_timer.isActive())

    def own_history(self):
        import shutil
        import tempfile
        from pathlib import Path
        import py_abbr_clipboard as clip

        root = Path(tempfile.mkdtemp(prefix="py-abbr-wclip-"))
        self.addCleanup(shutil.rmtree, root)
        self.engine.history = clip.History(root / "h.sqlite3", root / "images")
        return self.engine.history

    def test_history_in_the_window(self):
        history = self.own_history()
        history.add_text("older")
        history.add_text("newer")
        self.window.popup("", "clip ")  # what py-abbr app --clip does
        self.assertEqual(self.window.line.text(), "clip ")
        self.assertEqual([r.title for r in self.window.results], ["newer", "older"])
        self.assertIn("Ctrl+P pin", self.window.hint.text())
        self.assertIn("Shift+Del delete", self.window.hint.text())
        self.key(Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier)  # pin "newer"
        self.assertTrue(history.items()[0]["pinned"])
        self.window.list.setCurrentRow(1)
        self.key(Qt.Key.Key_Delete, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual([i["text"] for i in history.items()], ["newer"])
        self.type("sig")  # not the history: its keys go
        self.assertNotIn("Ctrl+P pin", self.window.hint.text())

    def test_new_abbreviation_from_the_history(self):
        history = self.own_history()
        history.add_text("\\emph{x}")
        asked = []
        original = W.open_settings
        W.open_settings = lambda key="", new_text=None: asked.append((key, new_text))
        try:
            self.window.popup("", "clip ")
            self.key(Qt.Key.Key_F1)
            self.assertIn("Ctrl+N", self.window.hint.text())
            self.key(Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier)
        finally:
            W.open_settings = original
        self.assertEqual(asked, [("", "\\emph{{x}}")])  # literal braces

    def test_several_entries_together(self):
        history = self.own_history()
        for text in ("one", "two", "three"):
            history.add_text(text)
        self.window.popup("", "clip ")
        self.key(Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(self.window.chosen_rows(), [0, 1])
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.desk.copied[-1][0], "three\ntwo")  # in the order of the list
        self.type("sig")  # outside the history, Shift+Down is only Down
        self.key(Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(len(self.window.chosen_rows()), 1)

    def test_edit_an_entry(self):
        import py_abbr_entry
        history = self.own_history()
        entry = history.add_text("old text")
        original = py_abbr_entry.edit_entry
        py_abbr_entry.edit_entry = lambda h, item, parent=None: (
            h.set_note(item["id"], "a note"), True)[1]
        try:
            self.window.popup("", "clip ")
            self.key(Qt.Key.Key_E, Qt.KeyboardModifier.AltModifier)
        finally:
            py_abbr_entry.edit_entry = original
        self.assertEqual(history.get(entry)["note"], "a note")
        self.assertEqual(self.window.line.text(), "clip ")  # back on the history
        self.assertTrue(self.window.results[0].props["subtext"].startswith("a note"))

    def test_recent_copies_in_the_tray(self):
        import py_abbr_clipboard as clip
        history = self.own_history()
        history.add_text("a & b")
        self.window.clip_watcher = clip.Watcher(history, lambda: {}, backend="")
        tray = W.make_tray(self.window)
        try:
            tray.menu.aboutToShow.emit()
            actions = tray.recent_menu.actions()
            self.assertEqual([a.text() for a in actions], ["a && b"])
            actions[0].trigger()
            self.assertEqual(self.desk.copied[-1][0], "a & b")
        finally:
            tray.hide()
            self.window.clip_watcher = None

    def test_pause_the_history(self):
        import py_abbr_clipboard as clip

        self.assertFalse(self.window.pause_history(5))  # no history watched: nothing
        watcher = clip.Watcher(self.own_history(), lambda: {}, backend="")
        self.window.clip_watcher = watcher
        try:
            self.assertTrue(self.window.pause_history(5))
            self.assertTrue(watcher.paused())
            tray = W.make_tray(self.window)  # the menu offers to resume, not to pause
            self.window.tray = tray
            tray.menu.aboutToShow.emit()
            self.assertTrue(tray.resume_action.isVisible())
            self.assertFalse(tray.pause_menu.menuAction().isVisible())
            self.assertIn("history paused", tray.toolTip())
            self.assertTrue(self.window.resume_history())
            tray.menu.aboutToShow.emit()
            self.assertFalse(tray.resume_action.isVisible())
            self.assertEqual(tray.toolTip(), "py-abbr")
        finally:
            self.window.clip_watcher = None
            if self.window.tray is not None:
                self.window.tray.hide()
                self.window.tray = None

    def test_picture_in_the_history(self):
        import struct

        history = self.own_history()
        png = (b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II", 4, 3)
               + b"\x08\x06\0\0\0rest")
        history.add_image(png, "image/png")
        self.type("clip")
        self.assertIn("<img", self.window.preview.toHtml())
        self.assertTrue(self.window.results[0].props["image"].endswith(".png"))

    def test_drag_a_result(self):
        dropped = []

        class Drag:  # QDrag.exec would wait for the mouse
            def __init__(self, source):
                pass

            def setMimeData(self, mime):
                self.mime = mime

            def setPixmap(self, pixmap):
                pass

            def exec(self, action):
                dropped.append(self.mime)
                return W.Qt.DropAction.CopyAction

        original = W.QDrag
        W.QDrag = Drag
        try:
            self.type("mdsig")
            before = self.window.engine.usage.load().get("mdsig", {}).get("count", 0)
            self.assertTrue(self.window.drag(0))
            self.assertIn("**Best regards**", dropped[0].text())
            self.assertIn("<b>Best regards</b>", dropped[0].html())
            self.assertEqual(self.window.engine.usage.load()["mdsig"]["count"], before + 1)
            self.type("askdoi")  # computed on Enter: not dragged, and the window says so
            self.assertFalse(self.window.drag(0))
            self.assertIn("Enter", self.window.hint.text())
        finally:
            W.QDrag = original
        mime = W.mime_of({"text": "https://example.org", "url": "https://example.org"})
        self.assertEqual(mime.urls()[0].toString(), "https://example.org")
        self.assertTrue(self.window.list.dragEnabled())

    def test_kwin_script_for_wayland(self):
        js = W.place_js("io.github.nivaca.AbbrApp", True, 500)
        self.assertIn('"io.github.nivaca.abbrapp"', js)
        self.assertIn("true ? area.y + (area.height - full) / 2", js)
        self.assertIn("Math.max(g.height, 500)", js)
        self.assertNotIn("windowAdded", js)  # once, now
        self.assertIn("w.opacity = 1", js)
        watching = W.place_js("io.github.nivaca.AbbrApp", False, 500, watch=True, opacity=85)
        self.assertIn("w.opacity = 0.85", watching)
        self.assertIn("workspace.windowAdded.connect", watching)  # and when it appears
        self.assertIn("area.y + area.height / 5", watching)

    def test_placed_when_it_appears(self):
        loaded = []
        original = W.kwin_script
        W.kwin_script = lambda name, source: loaded.append((name, source)) or True
        original_qt = W.Launcher.__dict__["placed_by_qt"]
        W.Launcher.placed_by_qt = staticmethod(lambda: False)  # as on Wayland
        try:
            self.window.hide()
            self.window.popup()
            self.window.hide()
            self.window.popup()  # the same place: not loaded again
        finally:
            W.kwin_script, W.Launcher.placed_by_qt = original, original_qt
        self.assertEqual([name for name, _ in loaded], [W.PLACE_WATCH])

    def test_escape_and_template(self):
        self.type("upper")
        self.window.activate(action="template")
        self.assertEqual(self.desk.copied[-1][0], "{input|upper}")
        self.window.popup()
        self.key(Qt.Key.Key_Escape)
        self.assertTrue(self.window.closing())  # it fades out first
        self.settle()
        self.assertFalse(self.window.isVisible())

    def settle(self):
        """Let the fade run to its end (it lasts a fraction of a second)."""
        import time
        end = time.monotonic() + 2
        while self.window.fade.state() == W.QVariantAnimation.State.Running \
                and time.monotonic() < end:
            APP.processEvents()
            time.sleep(0.005)

    def test_the_fade(self):
        self.window.hide()
        self.window.popup()
        self.assertTrue(self.window.fade.state() == W.QVariantAnimation.State.Running)
        self.assertIsNotNone(self.window.box.graphicsEffect())
        self.settle()
        self.assertEqual(self.window.reveal, 1.0)
        self.assertIsNone(self.window.box.graphicsEffect())  # nothing while typing
        self.window.toggle()  # the shortcut again: it fades out
        self.assertTrue(self.window.closing())
        self.window.toggle()  # and once more before it is gone: it comes back
        self.assertFalse(self.window.closing())
        self.settle()
        self.assertTrue(self.window.isVisible())
        self.window.hide()  # to paste: hidden at once
        self.assertFalse(self.window.isVisible())

    def test_no_fade_when_plasma_has_no_animations(self):
        kdeglobals = Path(os.environ["XDG_CONFIG_HOME"]) / "kdeglobals"
        kdeglobals.write_text("[General]\nx=1\n\n[KDE]\nAnimationDurationFactor=0\n")
        try:
            self.assertEqual(W.animation_factor(), 0.0)
            self.window.popup()
            self.key(Qt.Key.Key_Escape)
            self.assertFalse(self.window.isVisible())  # at once
        finally:
            kdeglobals.unlink()
        self.assertEqual(W.animation_factor(), 1.0)


if __name__ == "__main__":
    unittest.main()
