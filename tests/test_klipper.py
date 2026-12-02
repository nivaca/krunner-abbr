# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de --replace-klipper y --use-klipper, con un Plasma de mentira."""

import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path

import support
import py_abbr_klipper as k

support  # (se importa por las carpetas XDG temporales, antes que py_abbr_klipper)


class FakePlasma:
    """What replace_klipper and use_klipper ask of Plasma, kept in memory."""

    def __init__(self, tray_has_clipboard=True, meta_v="plasmashell"):
        self.tray = tray_has_clipboard
        self.shortcuts = {"plasmashell": [k.META_V] if meta_v == "plasmashell" else []}
        if meta_v not in ("plasmashell", None):
            self.shortcuts[meta_v] = [k.META_V]
        self.registered = []

    def running(self):
        return True

    def evaluate(self, script):
        enable = "if (true" in script
        changed = self.tray != enable
        self.tray = enable
        return str(int(changed))

    def keys(self, *keys):
        return list(keys)

    def accel(self, method, action, keys=None):
        if method == "setForeignShortcutKeys":
            self.shortcuts[action[0]] = list(keys)
        elif method == "doRegister":
            self.registered.append(action[0])
            self.shortcuts.setdefault(action[0], [])
        elif method == "unRegister":
            self.registered.remove(action[0])
            self.shortcuts.pop(action[0], None)

    def shortcut(self, component):
        return list(self.shortcuts.get(component, []))

    def owners(self, key):
        return [f"{c}/_launch" for c, keys in self.shortcuts.items() if key in keys]


class KlipperTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="py-abbr-klipper-"))
        self.addCleanup(shutil.rmtree, self.root)
        self.config = self.root / "abbreviations.toml"
        self.config.write_text('[settings]\nprefix = "ex"\n\n[clipboard]\nhistory = "klipper"\n'
                               'max_items = 50\n\n[abbr]\nem = "—"\n')
        self.autostart = []
        originals = (k.CONFIG_FILE, k.CLIP_DESKTOP, k.APPLICATIONS, k.WINDOW_DESKTOP)
        k.APPLICATIONS = self.root / "applications"
        k.CLIP_DESKTOP = k.APPLICATIONS / "io.github.nivaca.AbbrClip.desktop"
        k.WINDOW_DESKTOP = k.APPLICATIONS / "io.github.nivaca.AbbrKey.desktop"
        k.CONFIG_FILE = self.config
        self.addCleanup(self.restore, originals)

    def restore(self, originals):
        k.CONFIG_FILE, k.CLIP_DESKTOP, k.APPLICATIONS, k.WINDOW_DESKTOP = originals

    def history(self):
        return tomllib.loads(self.config.read_text())["clipboard"]

    def test_replace_and_undo(self):
        plasma = FakePlasma()
        lines = k.replace_klipper(plasma, self.autostart.append)
        self.assertEqual(self.history(), {"history": "own", "max_items": 50})  # rest kept
        self.assertEqual(self.autostart, [True])
        self.assertFalse(plasma.tray)
        self.assertEqual(plasma.shortcuts["plasmashell"], [])
        self.assertEqual(plasma.owners(k.META_V), [f"{k.CLIP_DESKTOP.name}/_launch"])
        self.assertIn("--clip", k.CLIP_DESKTOP.read_text())
        self.assertIn("Meta+V opens the clipboard history", lines)
        k.use_klipper(plasma)
        self.assertEqual(self.history()["history"], "klipper")
        self.assertTrue(plasma.tray)
        self.assertEqual(plasma.owners(k.META_V), ["plasmashell/_launch"])
        self.assertFalse(k.CLIP_DESKTOP.exists())

    def test_meta_v_of_someone_else_is_kept(self):
        plasma = FakePlasma(meta_v="org.other.desktop")
        lines = k.replace_klipper(plasma, self.autostart.append)
        self.assertEqual(plasma.owners(k.META_V), ["org.other.desktop/_launch"])
        self.assertTrue(any("taken by org.other.desktop" in line for line in lines))

    def test_meta_v_already_opening_the_history(self):
        k.APPLICATIONS.mkdir(parents=True)
        (k.APPLICATIONS / "net.local.mine.desktop").write_text(
            "[Desktop Entry]\nExec=py-abbr app --clip\n")
        plasma = FakePlasma(tray_has_clipboard=False, meta_v="net.local.mine.desktop")
        lines = k.replace_klipper(plasma, self.autostart.append)
        self.assertTrue(any("already opens" in line for line in lines))
        self.assertIn("the Clipboard was already off in the system tray", lines)

    def test_without_plasma_only_the_settings(self):
        lines = k.replace_klipper(None, self.autostart.append)
        self.assertEqual(self.history()["history"], "own")
        self.assertTrue(any("no Plasma" in line for line in lines))

    def test_history_line_added_when_missing(self):
        self.config.write_text('[abbr]\nem = "—"\n')
        k.set_history("own", self.config)
        data = tomllib.loads(self.config.read_text())
        self.assertEqual((data["clipboard"]["history"], data["abbr"]["em"]), ("own", "—"))
        self.config.write_text('[clipboard]\nimages = false\n[abbr]\n')
        k.set_history("own", self.config)
        self.assertEqual(tomllib.loads(self.config.read_text())["clipboard"],
                         {"history": "own", "images": False})

    def test_shortcuts_set_from_the_settings(self):
        meta_enter = 0x10000000 | 0x01000005
        ctrl_space = 0x04000000 | 0x20
        k.APPLICATIONS.mkdir(parents=True)
        # una hecha a mano en Preferencias del sistema, otra que no es de py-abbr
        (k.APPLICATIONS / "net.local.py-abbr-3.desktop").write_text(
            "[Desktop Entry]\nName=py-abbr\nExec=py-abbr app\n")
        (k.APPLICATIONS / "net.local.py-abbr-4.desktop").write_text(
            "[Desktop Entry]\nName=start\nExec=py-abbr app --hidden\n")
        plasma = FakePlasma(meta_v=None)
        plasma.shortcuts["net.local.py-abbr-3.desktop"] = [meta_enter]
        plasma.shortcuts["org.kde.krunner.desktop"] = [ctrl_space]
        self.assertEqual(k.shortcut_of(plasma, clip=False), meta_enter)
        self.assertEqual(k.shortcut_of(plasma, clip=True), 0)
        # otra tecla: la de py-abbr la toma, la hecha a mano la suelta
        meta_a = 0x10000000 | 0x41
        self.assertEqual(k.set_shortcut(plasma, False, meta_a), [])
        self.assertEqual(plasma.shortcuts["net.local.py-abbr-3.desktop"], [])
        self.assertEqual(plasma.shortcuts[k.WINDOW_DESKTOP.name], [meta_a])
        self.assertIn("Exec=", k.WINDOW_DESKTOP.read_text())
        self.assertNotIn("--clip", k.WINDOW_DESKTOP.read_text())
        self.assertEqual(k.shortcut_of(plasma, clip=False), meta_a)
        # a key of another program is not taken
        self.assertEqual(k.set_shortcut(plasma, False, ctrl_space),
                         ["org.kde.krunner.desktop/_launch"])
        self.assertEqual(plasma.shortcuts[k.WINDOW_DESKTOP.name], [meta_a])
        # the history, and then no key at all
        self.assertEqual(k.set_shortcut(plasma, True, k.META_V), [])
        self.assertIn("--clip", k.CLIP_DESKTOP.read_text())
        self.assertEqual(k.shortcut_of(plasma, clip=True), k.META_V)
        k.set_shortcut(plasma, False, 0)
        self.assertEqual(k.shortcut_of(plasma, clip=False), 0)

    def test_tray_script(self):
        self.assertIn('"org.kde.plasma.clipboard"', k.tray_script(False))
        self.assertIn("if (false", k.tray_script(False))

    def test_hint_only_once_and_only_with_klipper(self):
        class Bus:
            """Klipper on, off (plasmashell keeps the name, not the object), or none."""

            def __init__(self, klipper):
                self.klipper = klipper

            def get_object(self, service, path, introspect=True):
                assert not introspect  # it would log an ERROR when Klipper is off
                return self

            def get_dbus_method(self, name, interface=None):
                def call(*args):
                    if self.klipper != "on":
                        raise RuntimeError("No such object path '/klipper'")
                    return ""
                return call

        said, marker = [], self.root / "hint"
        self.assertFalse(k.klipper_hint(Bus("none"), lambda *a: said.append(a), marker))
        self.assertFalse(k.klipper_hint(Bus("off"), lambda *a: said.append(a), marker))
        self.assertTrue(k.klipper_hint(Bus("on"), lambda *a: said.append(a), marker))
        self.assertFalse(k.klipper_hint(Bus("on"), lambda *a: said.append(a), marker))
        self.assertEqual(len(said), 1)
        self.assertIn("--replace-klipper", said[0][1])


class AutostartTest(unittest.TestCase):
    """The autostart entry and the Meta+V one never name a Python that goes away."""

    def setUp(self):
        import py_abbr_app as app

        self.app = app
        self.addCleanup(app.AUTOSTART.unlink, missing_ok=True)
        self.python = app.sys.executable
        self.addCleanup(setattr, app.sys, "executable", self.python)

    def test_a_uv_build_python_is_not_written(self):
        app = self.app
        app.sys.executable = str(Path.home() / ".cache/uv/builds-v0/.tmpX/bin/python")
        line = app.launcher("--hidden")
        self.assertNotIn(".cache", line)
        self.assertTrue(line.endswith("py_abbr_app.py --hidden"))
        app.sys.executable = self.python  # a lasting one stays as it is
        self.assertTrue(app.launcher("--clip").startswith(self.python))
        self.assertIn("py_abbr_app.py --clip", k.exec_line())

    def test_a_broken_entry_is_found(self):
        app = self.app
        self.assertFalse(app.autostart_broken())  # none at all
        app.set_autostart(True)
        self.assertFalse(app.autostart_broken())
        app.AUTOSTART.write_text("[Desktop Entry]\nExec=/gone/bin/python "
                                 "/x/py_abbr_app.py --hidden\n")
        self.assertTrue(app.autostart_broken())
        app.AUTOSTART.write_text("[Desktop Entry]\nExec=/usr/bin/python3 "
                                 "/x/krunner_abbr_app.py --hidden\n")
        self.assertTrue(app.autostart_broken())
        app.AUTOSTART.write_text("[Desktop Entry]\nExec=py-abbr app --hidden\n")
        self.assertFalse(app.autostart_broken())


if __name__ == "__main__":
    unittest.main()
