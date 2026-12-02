# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas del runner de KRunner, sin bus: que sus respuestas se puedan mandar por D-Bus."""

import unittest

import support
import dbus
import dbus.lowlevel
import dbus.service


class Service(unittest.TestCase):
    def setUp(self):
        self.desk = support.desktop("hello world")
        # sin bus de verdad: el objeto no se registra
        self.saved = (dbus.service.Object.__init__, dbus.service.BusName, dbus.SessionBus)
        dbus.service.Object.__init__ = lambda self, *a, **k: None
        dbus.service.BusName = lambda *a, **k: None
        dbus.SessionBus = lambda *a, **k: None
        import py_abbr_krunner
        from py_abbr_config import Usage

        self.runner = py_abbr_krunner.Runner(support.config(), Usage())

    def tearDown(self):
        dbus.service.Object.__init__, dbus.service.BusName, dbus.SessionBus = self.saved

    def test_match_serializes(self):
        for query in ("ex", "ex sig", "ex case ab", "ex |upper x", "ex clip", "ex sig|paste"):
            results = self.runner.Match(query)
            self.assertTrue(results, query)
            message = dbus.lowlevel.SignalMessage("/x", "a.b", "c")
            message.append(results, signature="a(sssida{sv})")  # raises if a type is wrong

    def test_a_nul_byte_still_serializes(self):
        # "AGE=" is the base64 of "\x00a": D-Bus refuses that byte in a string
        results = self.runner.Match("ex |unbase64 AGE=")
        message = dbus.lowlevel.SignalMessage("/x", "a.b", "c")
        message.append(results, signature="a(sssida{sv})")
        self.assertIn("\u2400a", [str(r[1]) for r in results])
        self.runner.Run(str(results[0][0]), "")
        self.assertEqual(self.desk.copied[-1][0], "\x00a")  # the text as it is

    def test_config_and_run(self):
        self.assertEqual(str(self.runner.Config()["MatchRegex"]), "(?i)^ex")
        self.runner.Match("ex sig")
        self.runner.Run("sig\x1f\x1f", "")
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        self.runner.Teardown()
        self.assertEqual(self.runner.engine.shown, {})


if __name__ == "__main__":
    unittest.main()
