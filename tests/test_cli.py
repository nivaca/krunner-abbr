# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de la línea de comandos, de las páginas de ayuda y de la orden de la ventana."""

import os
import subprocess
import sys
import unittest

import support
from py_abbr_filters import FILTERS


def cli(*args: str, script: str = "py_abbr.py") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(support.ROOT / script), *args],
                          capture_output=True, text=True, env=os.environ, timeout=60,
                          stdin=subprocess.DEVNULL)


class Cli(unittest.TestCase):
    def test_expand_and_list(self):
        out = cli("--expand", "ex", "sig").stdout
        self.assertIn("[exact ] sig: Best,", out)
        self.assertIn("[exact ] letter: (asks for input)", cli("--expand", "ex", "letter").stdout)
        self.assertGreater(len(cli("--list").stdout.splitlines()), 50)

    def test_old_names_still_run(self):
        """What install.sh registered as krunner_abbr.py (until 3.0.0) keeps working."""
        self.assertIn("[exact ] sig: Best,", cli("--expand", "ex", "sig",
                                                 script="krunner_abbr.py").stdout)
        self.assertIn("--hidden", cli("--help", script="krunner_abbr_app.py").stdout)

    def test_pages(self):
        support.desktop("")
        import py_abbr_help as h

        cfg = support.config()
        page = h.help_page(cfg)
        for name in FILTERS:
            self.assertIn(f"|{name}", page)
        self.assertIn("sig", h.list_page(cfg))

    def test_app_help_needs_no_display(self):
        done = cli("--help", script="py_abbr_app.py")
        self.assertEqual(done.returncode, 0)
        self.assertIn("--hidden", done.stdout)

    def test_pause_history_asks_the_running_app(self):
        import contextlib
        import io

        import dbus
        import py_abbr_app

        calls = []

        class Bus:  # never the real session: it would pause the real history
            def __init__(self, answer=True, running=True):
                self.answer, self.running = answer, running

            def get_object(self, *args, **kwargs):
                if not self.running:
                    raise dbus.DBusException("no app")
                return self

            def get_dbus_method(self, name, iface):
                return lambda *args: calls.append((name, *args)) or self.answer

        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(py_abbr_app.history_command(Bus(), 10, False), 0)
            self.assertEqual(py_abbr_app.history_command(Bus(), 0, False), 0)
            self.assertEqual(py_abbr_app.history_command(Bus(), None, True), 0)
            self.assertEqual(py_abbr_app.history_command(Bus(answer=False), 5, False), 1)
            self.assertEqual(py_abbr_app.history_command(Bus(running=False), 5, False), 1)
        self.assertEqual(calls[:3], [("PauseHistory", 10.0), ("PauseHistory", 0.0),
                                     ("ResumeHistory",)])
        self.assertIn("paused for 10 minutes", out.getvalue())
        self.assertIn("not running", out.getvalue())

    def test_hidden_and_no_tray_refused(self):
        done = cli("--hidden", "--no-tray", script="py_abbr_app.py")
        self.assertEqual(done.returncode, 2)
        self.assertIn("can't go together", done.stderr)
        shown = cli("--help", script="py_abbr_app.py").stdout
        self.assertIn("--no-tray", shown)
        self.assertIn("--clip", shown)
        self.assertIn("--replace-klipper", shown)
        self.assertIn("--use-klipper", shown)

    def test_app_asks_the_running_one(self):
        import py_abbr_app as app

        calls = []

        class Bus:  # a running app that answers
            def get_object(self, name, path, introspect=True):

                class Obj:
                    def get_dbus_method(self, method, iface):
                        return lambda *a: calls.append((name, path, method, iface, a))
                return Obj()

        self.assertTrue(app.call_running("Toggle", "tok", bus=Bus()))
        self.assertEqual(calls, [(app.APP_SERVICE, app.APP_PATH, "Toggle", app.APP_SERVICE,
                                  ("tok",))])


if __name__ == "__main__":
    unittest.main()
