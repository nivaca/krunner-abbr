"""Dónde corre py-abbr: las órdenes del sistema desde Flatpak (flatpak-spawn --host), la
orden que arranca el programa instalado (Flatpak, AppImage) y cómo la reconocen los
atajos de Klipper."""

import os
import shutil
import subprocess
import unittest
from types import SimpleNamespace

import support
import py_abbr_app as app
import py_abbr_host as host
import py_abbr_klipper as klipper


class Where(unittest.TestCase):
    """Pone IN_FLATPAK y APPIMAGE como si el programa corriera en otro sitio."""

    def place(self, flatpak=False, appimage=""):
        old = host.IN_FLATPAK, host.APPIMAGE
        host.IN_FLATPAK, host.APPIMAGE = flatpak, appimage
        self.addCleanup(lambda: setattr(host, "IN_FLATPAK", old[0]) or setattr(host, "APPIMAGE", old[1]))
        host._host_which.cache_clear()
        self.addCleanup(host._host_which.cache_clear)


class HostCommands(Where):
    def test_outside_flatpak_unchanged(self):
        self.place()
        self.assertEqual(host.host_cmd(["wl-copy", "--primary"]), ["wl-copy", "--primary"])
        self.assertEqual(host.shell_cmd("tr a-z A-Z"), ["sh", "-c", "tr a-z A-Z"])

    def test_inside_flatpak_through_flatpak_spawn(self):
        self.place(flatpak=True)
        self.assertEqual(host.host_cmd(["kdialog", "--inputbox", "Name"]),
                         ["flatpak-spawn", "--host", "kdialog", "--inputbox", "Name"])
        # watch: the host command ends with flatpak-spawn (a timeout kills it)
        self.assertEqual(host.host_cmd(["wl-paste"], watch=True)[:3],
                         ["flatpak-spawn", "--host", "--watch-bus"])

    def test_only_changed_variables_go_to_the_host(self):
        self.place(flatpak=True)
        env = dict(os.environ, ABBR_ARG="x y", ABBR_ASK1="hola")
        cmd = host.shell_cmd("echo $ABBR_ARG", env)
        self.assertEqual(cmd[:3], ["flatpak-spawn", "--host", "--watch-bus"])
        self.assertEqual(sorted(a for a in cmd if a.startswith("--env=")),
                         ["--env=ABBR_ARG=x y", "--env=ABBR_ASK1=hola"])
        self.assertEqual(cmd[-3:], ["sh", "-c", "echo $ABBR_ARG"])

    def test_which_asks_the_host_once(self):
        self.place(flatpak=True)
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            found = cmd[-1] == "wl-copy"
            return SimpleNamespace(returncode=0 if found else 1,
                                   stdout="/usr/bin/wl-copy\n" if found else "")

        real = subprocess.run
        subprocess.run = fake_run
        self.addCleanup(setattr, subprocess, "run", real)
        self.assertEqual(host.which("wl-copy"), "/usr/bin/wl-copy")
        self.assertEqual(host.which("wl-copy"), "/usr/bin/wl-copy")
        self.assertIsNone(host.which("ydotool"))
        self.assertEqual(len(calls), 2)  # (the answer is kept)
        self.assertEqual(calls[0][:2], ["flatpak-spawn", "--host"])

    def test_which_outside_flatpak(self):
        self.place()
        self.assertEqual(host.which("sh"), shutil.which("sh"))


class Launcher(Where):
    def test_flatpak(self):
        self.place(flatpak=True)
        self.assertEqual(host.self_command(), ["flatpak", "run", host.FLATPAK_ID])
        self.assertEqual(app.launcher("--clip"), "flatpak run io.github.nivaca.AbbrApp app --clip")

    def test_appimage(self):
        self.place(appimage="/home/me/Apps/py-abbr-4.8.0-x86_64.AppImage")
        self.assertEqual(app.launcher("--hidden"),
                         "/home/me/Apps/py-abbr-4.8.0-x86_64.AppImage app --hidden")
        # a path with spaces is quoted, as before
        self.place(appimage="/home/me/My Apps/py-abbr-4.8.0-x86_64.AppImage")
        self.assertEqual(app.launcher(), '"/home/me/My Apps/py-abbr-4.8.0-x86_64.AppImage" app')

    def test_source(self):
        self.place()
        self.assertIsNone(host.self_command())
        self.assertIn("py_abbr_app.py", app.launcher())


class KlipperKnowsThem(unittest.TestCase):
    """runs_command reconoce los atajos que apuntan al Flatpak o a la AppImage."""

    def test_commands(self):
        folder = klipper.APPLICATIONS
        # (la carpeta de prueba, nunca la de verdad)
        self.assertTrue(folder.is_relative_to(support.WORK))
        folder.mkdir(parents=True, exist_ok=True)
        cases = {
            "flatpak run io.github.nivaca.AbbrApp app --clip": (True, False),
            "flatpak run io.github.nivaca.AbbrApp app": (False, True),
            "/opt/py-abbr-4.8.0-x86_64.AppImage app --clip": (True, False),
            '"/home/me/My Apps/py-abbr-4.8.0-x86_64.AppImage" app': (False, True),
            "flatpak run io.github.nivaca.AbbrApp app --hidden": (False, False),
            "/opt/other.AppImage app --clip": (False, False),
        }
        for i, (command, (clip, window)) in enumerate(cases.items()):
            name = f"test-host-{i}.desktop"
            (folder / name).write_text(f"[Desktop Entry]\nExec={command}\n")
            self.addCleanup((folder / name).unlink)
            with self.subTest(command=command):
                self.assertEqual(klipper.runs_command(name, True), clip)
                self.assertEqual(klipper.runs_command(name, False), window)

    def test_flatpak_menu_entry(self):
        """The entry Flatpak exports for the menu runs the window too."""
        folder = klipper.desktop_folders()[1]
        self.assertTrue(folder.is_relative_to(support.WORK))
        folder.mkdir(parents=True, exist_ok=True)
        entry = folder / "test-host-flatpak.desktop"
        entry.write_text("[Desktop Entry]\nExec=/usr/bin/flatpak run --branch=master "
                         "--arch=x86_64 --command=py-abbr io.github.nivaca.AbbrApp app\n")
        self.addCleanup(entry.unlink)
        self.assertTrue(klipper.runs_command(entry.name, False))
        self.assertFalse(klipper.runs_command(entry.name, True))


if __name__ == "__main__":
    unittest.main()
