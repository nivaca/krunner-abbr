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
        import krunner_abbr_service
        from krunner_abbr_config import Usage

        self.runner = krunner_abbr_service.Runner(support.config(), Usage())

    def tearDown(self):
        dbus.service.Object.__init__, dbus.service.BusName, dbus.SessionBus = self.saved

    def test_match_serializes(self):
        for query in ("ex", "ex sig", "ex case ab", "ex |upper x", "ex clip", "ex sig|paste"):
            results = self.runner.Match(query)
            self.assertTrue(results, query)
            message = dbus.lowlevel.SignalMessage("/x", "a.b", "c")
            message.append(results, signature="a(sssida{sv})")  # raises if a type is wrong

    def test_config_and_run(self):
        self.assertEqual(str(self.runner.Config()["MatchRegex"]), "(?i)^ex")
        self.runner.Match("ex sig")
        self.runner.Run("sig\x1f\x1f", "")
        self.assertEqual(self.desk.copied[-1][0], "Best,\nYour Name")
        self.runner.Teardown()
        self.assertEqual(self.runner.engine.shown, {})


if __name__ == "__main__":
    unittest.main()
