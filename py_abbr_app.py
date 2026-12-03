#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""La aplicación independiente: una ventanita de búsqueda que no necesita KRunner.

Hay una sola instancia. Esta orden es lo que corre la combinación de teclas, así que
primero mira, solo con D-Bus, si la aplicación ya corre: entonces le pide que muestre o
esconda la ventana y termina, sin cargar Qt ni el motor. Si no corre, la arranca
(py_abbr_window).
"""

import argparse
import os
import shlex
import shutil
import sys
import tempfile
from pathlib import Path

from py_abbr_host import self_command

if sys.version_info < (3, 14):
    sys.exit("py-abbr needs Python 3.14 or later.")

# el texto de --help va en inglés, como la interfaz
HELP = """Abbreviations without KRunner: a small search window that expands your
abbreviations, with the same configuration as the KRunner runner.

Give the command "py-abbr app" a global shortcut in your desktop settings:
the first time it starts the app, after that it shows or hides its window.
Type an abbreviation (no keyword needed), |filters, "case …" or "clip …".
Enter copies the result; Ctrl+Enter (or |paste at the end) also pastes it.
With --no-tray it runs this time on its own, beside the installed one, and ends
with its window."""

APP_SERVICE = "io.github.nivaca.AbbrApp"
APP_PATH = "/app"
APP_ID = APP_SERVICE  # the Wayland app id, and the name of the .desktop file
# arrancar con la sesión: un .desktop en la carpeta autostart (XDG), en Plasma y en GNOME
AUTOSTART = (Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
             / "autostart" / f"{APP_ID}.desktop")


def autostart_enabled() -> bool:
    return AUTOSTART.is_file()


PACKAGE_DIR = Path("/usr/share/py-abbr")  # where the RPM puts the program


def passing_python(python: str) -> bool:
    """Whether python lives in a folder that goes away (a uv build, a temporary folder):
    a .desktop file must not name it."""
    folders = (Path.home() / ".cache", Path(tempfile.gettempdir()))
    return any(Path(python).is_relative_to(f) for f in folders) or not Path(python).exists()


def launcher(*args: str) -> str:
    """The command line that runs this program with args, for a .desktop file: `py-abbr
    app` from the package, `flatpak run … app` from the Flatpak, the AppImage's path and
    app from the AppImage; from the source, this Python and this file, or python3 if
    this Python is a passing one."""
    installed = self_command()
    if installed:
        # Flatpak ("flatpak run io.github.nivaca.AbbrApp app") o AppImage (su ruta)
        cmd = [*installed, "app"]
    elif Path(__file__).resolve().parent == PACKAGE_DIR and shutil.which("py-abbr"):
        cmd = ["py-abbr", "app"]
    else:
        python = sys.executable
        if passing_python(python):
            python = shutil.which("python3") or "/usr/bin/python3"
        # sin resolver los enlaces: ~/Dropbox sigue siendo ~/Dropbox
        cmd = [python, os.path.abspath(__file__)]
    return " ".join(f'"{a}"' if " " in a else a for a in (*cmd, *args))


def autostart_broken() -> bool:
    """Whether the autostart entry names a Python that is gone, or the files of the
    old name (krunner-abbr): then it is written again."""
    if not AUTOSTART.is_file():
        return False
    text = AUTOSTART.read_text(errors="replace")
    exec_line = next((l[5:] for l in text.splitlines() if l.startswith("Exec=")), "")
    try:
        program = shlex.split(exec_line)[0]
    except (ValueError, IndexError):
        return True
    return "krunner_abbr" in text or (program.startswith("/") and not Path(program).exists())


def set_autostart(on: bool) -> None:
    """Start the app with the session, hidden (only the tray icon), or stop doing so."""
    if not on:
        AUTOSTART.unlink(missing_ok=True)
        return
    exec_line = launcher("--hidden")
    AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
    AUTOSTART.write_text(f"""[Desktop Entry]
Type=Application
Name=py-abbr
GenericName=Abbreviation expander
Comment=Expand abbreviations and copy or paste them, without KRunner
Icon=edit-paste
Exec={exec_line}
Terminal=false
X-GNOME-Autostart-enabled=true
""")


def call_running(method: str, *args, bus=None) -> bool:
    """Call method on the running instance; False if there is none."""
    import dbus

    try:
        obj = (bus or dbus.SessionBus()).get_object(APP_SERVICE, APP_PATH, introspect=False)
        obj.get_dbus_method(method, APP_SERVICE)(*args)
        return True
    except dbus.DBusException:
        return False


def history_command(bus, pause: float | None, resume: bool) -> int:
    """--pause-history and --resume-history, asked of the running app; the exit code."""
    import dbus

    try:
        obj = bus.get_object(APP_SERVICE, APP_PATH, introspect=False)
        if resume:
            done = obj.get_dbus_method("ResumeHistory", APP_SERVICE)()
        else:
            done = obj.get_dbus_method("PauseHistory", APP_SERVICE)(dbus.Double(pause or 0))
    except dbus.DBusException:
        print("the app is not running", file=sys.stderr)
        return 1
    if not done:
        print("py-abbr is not keeping the clipboard history ([clipboard] history)",
              file=sys.stderr)
        return 1
    if resume:
        print("the clipboard history is kept again")
    else:
        print(f"the clipboard history is paused for {pause:g} minutes" if pause
              else "the clipboard history is paused, until --resume-history")
    return 0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="py-abbr app", description=HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hidden", action="store_true",
                    help="start in the background (for autostart): only the tray icon")
    ap.add_argument("--show", action="store_true",
                    help="always show the window, also when it is open (no toggle)")
    ap.add_argument("--no-tray", action="store_true",
                    help="this time a program of its own, beside the one that may be running: "
                         "no tray icon, and it ends with its window (to try a version from "
                         "the source without closing the installed one)")
    ap.add_argument("--clip", action="store_true",
                    help="open the window on the clipboard history (a shortcut such as "
                         "Meta+V)")
    ap.add_argument("--welcome", action="store_true",
                    help="show the first steps again: a shortcut, start with the session, "
                         "the clipboard history")
    history = ap.add_mutually_exclusive_group()
    history.add_argument("--pause-history", type=float, metavar="MINUTES", nargs="?", const=0,
                         help="keep nothing in the clipboard history for MINUTES (without "
                              "them, until --resume-history)")
    history.add_argument("--resume-history", action="store_true",
                         help="keep the clipboard history again")
    ap.add_argument("--quit", action="store_true", help="quit the running app")
    klipper = ap.add_mutually_exclusive_group()
    klipper.add_argument("--replace-klipper", action="store_true",
                         help="use py-abbr's clipboard history instead of Klipper: turn "
                              "Klipper off in the system tray, give Meta+V to --clip, and "
                              "start the window with the session")
    klipper.add_argument("--use-klipper", action="store_true",
                         help="undo --replace-klipper: Klipper and its Meta+V again")
    args = ap.parse_args(argv)
    if args.replace_klipper or args.use_klipper:
        import py_abbr_klipper

        sys.exit(py_abbr_klipper.main(replace=args.replace_klipper))
    if args.hidden and args.no_tray:
        print("py-abbr app: --hidden and --no-tray can't go together", file=sys.stderr)
        sys.exit(2)
    token = os.environ.pop("XDG_ACTIVATION_TOKEN", "")

    import dbus

    # una conexión aparte, sin bucle de GLib: si la aplicación arranca aquí, la suya
    # tiene que crearse después de DBusGMainLoop
    bus = dbus.SessionBus(private=True)
    try:
        if args.quit:
            if not call_running("Quit", bus=bus):
                print("the app is not running", file=sys.stderr)
            return
        if args.pause_history is not None or args.resume_history:
            sys.exit(history_command(bus, args.pause_history, args.resume_history))
        # --no-tray no le pasa nada al que corre: es otro programa
        if bus.name_has_owner(APP_SERVICE) and not args.no_tray:
            if args.welcome:
                call_running("Welcome", bus=bus)
            elif args.clip:
                call_running("ShowClip", token, bus=bus)
            elif not args.hidden:
                call_running("Show" if args.show else "Toggle", token, bus=bus)
            return
    finally:
        bus.close()

    import locale

    import py_abbr_window

    locale.setlocale(locale.LC_ALL, "")
    py_abbr_window.run(args.hidden, args.show, token, no_tray=args.no_tray, clip=args.clip,
                       welcome=args.welcome)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
