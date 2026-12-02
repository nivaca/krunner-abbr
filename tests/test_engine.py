# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas del motor común: resultados de una consulta y lo que hace Enter."""

import unittest

import support
from gi.repository import GLib

from py_abbr_config import Usage
from py_abbr_engine import Engine, Result
from py_abbr_match import CASE_ID, FILTER_ID, PASTE_ID


def wait(seconds: float) -> None:
    """Run GLib's loop a while, for the timers and threads of pasting."""
    loop = GLib.MainLoop()
    GLib.timeout_add(int(seconds * 1000), loop.quit)
    loop.run()


class WindowSettings(unittest.TestCase):
    def test_defaults_and_wrong_values(self):
        from py_abbr_config import WINDOW_DEFAULTS, window_settings

        self.assertEqual(window_settings({}), WINDOW_DEFAULTS)
        self.assertEqual(WINDOW_DEFAULTS["recent_count"], 10)  # the last ten, on opening
        self.assertEqual(WINDOW_DEFAULTS["rows"], 10)  # and room for all of them
        checked = window_settings({"width": 5000, "rows": 1, "color_scheme": "pink",
                                   "preview": "yes", "font_size": 2, "font": " Noto Serif "})
        self.assertEqual((checked["width"], checked["rows"]), (1600, 3))
        self.assertEqual(checked["color_scheme"], "system")
        self.assertIs(checked["preview"], True)  # a string is not a bool: the default
        self.assertEqual((checked["font_size"], checked["font"]), (0.0, "Noto Serif"))

    def test_tray_icon_from_its_old_place(self):
        from py_abbr_config import window_settings

        self.assertIs(window_settings({}, {"tray_icon": False})["tray_icon"], False)
        self.assertIs(window_settings({"tray_icon": True}, {"tray_icon": False})["tray_icon"],
                      True)


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.desk = support.desktop("hello world")
        self.engine = Engine(support.config(), Usage(), "test.Abbr", "/test")
        self.engine.active_window = lambda callback: callback(["org.kde.konsole"])

    def ids(self, query: str) -> list[str]:
        return [r.id for r in self.engine.match(query)]

    def test_results_are_named(self):
        result = self.engine.match("ex sig")[0]
        self.assertIsInstance(result, Result)
        self.assertEqual(result.id, "sig\x1f\x1f")
        self.assertEqual(result.props["actions"], ["template", "edit"])
        self.assertEqual(self.engine.shown[result.id], "Best,\nYour Name")

    def test_closer_names_and_fallbacks(self):
        ranked = sorted(self.engine.match("ex iso"), key=lambda r: -r.relevance)
        self.assertEqual(ranked[0].id.split("\x1f")[0], "isod")  # before isodt
        results = self.engine.match("ex lucidus sidera")  # nothing: the fallback
        self.assertEqual([r.id for r in results], ["web\x1flucidus sidera\x1f"])
        self.assertEqual(results[0].props["reason"], "nothing else matches")
        self.assertIn("lucidus%20sidera", self.engine.shown[results[0].id])

    def test_clipboard_read_once_per_query(self):
        self.engine.match("ex")  # the full list: many abbreviations use the clipboard
        self.assertEqual(self.desk.reads, 1)
        self.engine.match("ex upper")
        self.assertEqual(self.desk.reads, 2)

    def test_drag_payload(self):
        def payload(query):
            first = self.engine.match(query)[0]
            return self.engine.drag_payload(first.id)

        self.assertEqual(payload("ex isod")["key"], "isod")
        self.assertNotIn("html", payload("ex isod"))
        md = payload("ex mdsig")
        self.assertIn("<b>Best regards</b>", md["html"])
        self.assertIn("**Best regards**", md["text"])
        self.assertTrue(payload("ex logeion amo")["url"].startswith("https://"))
        self.assertIsNone(payload("ex askdoi"))  # asks first: nothing to drag yet
        self.assertIsNone(payload("ex settings"))  # a command
        self.assertEqual(payload("ex |upper abc")["text"], "ABC")

    def test_case_and_filters(self):
        self.assertIn(CASE_ID + "upper\x1f", self.ids("ex case"))
        result = self.engine.match("ex |upper abc")[0]
        self.assertEqual((result.id, result.title), (FILTER_ID + "|upper\x1fabc", "ABC"))
        self.assertTrue(all(i.startswith(PASTE_ID) for i in self.ids("ex sig|paste")))

    def test_enter_copies(self):
        self.engine.match("ex sig")
        self.engine.run("sig\x1f\x1f")
        self.assertEqual(self.desk.copied, [("Best,\nYour Name", None)])

    def test_template_action(self):
        self.engine.match("ex upper")
        self.engine.run("upper\x1f\x1f", "template")
        self.assertEqual(self.desk.copied[-1][0], "{input|upper}")

    def test_paste_uses_the_window_keys_and_cursor(self):
        self.engine.match("ex emc|paste")
        self.engine.run(PASTE_ID + "emc\x1f\x1f")
        self.assertFalse(self.engine.idle())  # the paste is still to come
        wait(0.8)
        self.assertEqual(self.desk.copied[0], ("\\emph{}", None))
        self.assertEqual(self.desk.pasted, [("ctrl+shift+v", 1)])  # Konsole, then one Left
        from py_abbr_clipboard import being_pasted
        self.assertTrue(being_pasted("\\emph{}"))  # the history doesn't keep it
        self.assertFalse(being_pasted("hello world"))
        wait(0.6)
        self.assertTrue(self.engine.idle())
        # then the clipboard as it was before
        self.assertEqual(self.desk.copied, [("\\emph{}", None), ("hello world", None)])

    def test_paste_without_putting_back(self):
        self.engine.cfg.restore_clipboard = False
        self.engine.cfg.reload_if_changed = lambda: None  # keep it so
        self.engine.match("ex emc|paste")
        self.engine.run(PASTE_ID + "emc\x1f\x1f")
        wait(1.4)
        self.assertTrue(self.engine.idle())
        self.assertEqual(self.desk.copied, [("\\emph{}", None)])

    def test_characters_by_name(self):
        results = self.engine.match("ex char e acute")
        self.assertEqual(results[0].title, "é")
        self.assertEqual(results[0].props["subtext"], "U+00E9 · LATIN SMALL LETTER E WITH ACUTE")
        self.assertNotIn("sig", [r.id.split("\x1f")[0] for r in results])  # only characters
        self.engine.run(results[0].id)
        self.assertEqual(self.desk.copied[-1][0], "é")
        self.assertEqual(self.engine.match("ex char U+2014")[0].title, "—")
        self.assertIn("LATIN SMALL LETTER SHARP S", self.engine.match("ex char ß")[0].props["subtext"])
        hint = self.engine.match("ex char qqqzzz")
        self.assertEqual((len(hint), hint[0].id), (1, "\x19"))
        self.engine.run(hint[0].id)  # the hint copies nothing
        self.assertNotEqual(self.desk.copied[-1][0], "")

    def test_when_and_where(self):
        import time
        now = time.time()
        self.assertEqual(Engine.when_where({"used": now}), "copied just now")
        self.assertEqual(Engine.when_where({"used": now - 300, "app": "kate"}),
                         "copied 5 min ago in kate")
        self.assertEqual(Engine.when_where({"used": now - 90000}), "copied yesterday")
        self.assertEqual(Engine.when_where({"used": now - 3 * 86400}), "copied 3 days ago")

    def test_one_answer_for_all_who_ask_the_window(self):
        got = []
        self.engine.window_callbacks = [got.append]  # someone asked already
        Engine.active_window(self.engine, got.append)  # it does not ask KWin again
        self.assertEqual(len(self.engine.window_callbacks), 2)
        self.engine.report_window("Kate|org.kde.kate")
        self.assertEqual(got, [["kate", "org.kde.kate"]] * 2)
        self.assertTrue(self.engine.idle())

    def test_plain_paste_of_formatted(self):
        self.engine.match("ex mdsig")
        self.engine.run("mdsig\x1f\x1f")
        self.assertIsNotNone(self.desk.copied[-1][1])  # copied with its HTML
        self.engine.run("mdsig\x1f\x1f", plain=True)
        self.assertIsNone(self.desk.copied[-1][1])

    def test_focus_for_apps(self):
        from py_abbr_engine import FOCUS_JS

        js = FOCUS_JS.format(service="a.b", path="/x", iface="a.b")
        self.assertIn('callDBus("a.b", "/x", "a.b", "ReportFocus"', js)
        self.assertIn("workspace.windowActivated.connect(report)", js)
        self.assertFalse(self.engine.watch_focus())  # the tests: never the real KWin
        self.engine.report_focus("Kate|org.kde.kate")
        self.assertEqual(self.engine.focus_apps, ["kate", "org.kde.kate"])
        self.engine.report_focus("|")
        self.assertIsNone(self.engine.focus_apps)

    def test_kwin_answers_on_the_interface_given(self):
        from py_abbr_engine import WINDOW_JS

        engine = Engine(support.config(), Usage(), "io.x.App.p42", "/app", iface="io.x.App")
        js = WINDOW_JS.format(service=engine.service, path=engine.path, iface=engine.iface)
        self.assertIn('callDBus("io.x.App.p42", "/app", "io.x.App", "ReportWindow"', js)
        self.assertEqual(Engine(support.config(), Usage(), "a.b", "/x").iface, "a.b")

    def test_errors_are_results(self):
        self.engine.cfg.abbrs["broken"] = {"key": "broken", "text": "{nosuch}"}
        result = self.engine.match("ex broken")[0]
        self.assertEqual(result.icon, "dialog-error")


if __name__ == "__main__":
    unittest.main()
