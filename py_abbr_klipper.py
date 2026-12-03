# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Cambia Klipper por el historial de py-abbr en Plasma, o vuelve a Klipper.

`py-abbr app --replace-klipper` hace en la sesión del usuario lo que el README explica a
mano (un RPM no puede: no corre en la sesión de nadie):

1. quita el Portapapeles de la bandeja del sistema (con el guion de Plasma, por D-Bus);
2. le quita Meta+V a Klipper y se lo da a `py-abbr app --clip` (por kglobalaccel), salvo
   que otro atajo ya lo tenga;
3. pone `history = "own"` en [clipboard] y arranca la ventana con la sesión.

`--use-klipper` lo deshace. Fuera de Plasma solo hace el paso 3. Klipper corre dentro de
plasmashell y se va del todo al volver a entrar en la sesión.
"""

import os
import re
import sys
from pathlib import Path

from py_abbr_config import CONFIG_FILE, STATE_DIR

CLIPBOARD_APPLET = "org.kde.plasma.clipboard"  # Klipper's entry of the system tray
APPLICATIONS = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) \
    / "applications"
CLIP_DESKTOP = APPLICATIONS / "io.github.nivaca.AbbrClip.desktop"
WINDOW_DESKTOP = APPLICATIONS / "io.github.nivaca.AbbrKey.desktop"  # the window's shortcut
MENU_ENTRY = "io.github.nivaca.AbbrApp.desktop"  # "py-abbr" in the application menu
# action ids of kglobalaccel: component, action, their friendly names
KLIPPER_ACTION = ["plasmashell", "show-on-mouse-pos", "plasmashell",
                  "Show Clipboard Items at Mouse Position"]
OWN_ACTION = [CLIP_DESKTOP.name, "_launch", "py-abbr clipboard history",
              "py-abbr clipboard history"]
META_V = 0x10000000 | 0x56  # Qt::META | Qt::Key_V, as kglobalaccel keeps it

# El guion de Plasma: la lista de entradas de cada bandeja, con o sin el Portapapeles
TRAY_JS = """
var changed = 0;
panels().forEach(function (panel) {
  panel.widgets("org.kde.plasma.systemtray").forEach(function (tray) {
    tray.currentConfigGroup = ["General"];
    var items = tray.readConfig("extraItems", []).filter(function (i) { return i; });
    var has = items.indexOf("%(applet)s") >= 0;
    if (%(enable)s && !has) items.push("%(applet)s");
    else if (!%(enable)s && has) items.splice(items.indexOf("%(applet)s"), 1);
    else return;
    tray.writeConfig("extraItems", items);
    tray.reloadConfig();
    changed++;
  });
});
print(changed);
"""


def tray_script(enable: bool) -> str:
    return TRAY_JS % {"applet": CLIPBOARD_APPLET, "enable": "true" if enable else "false"}


def exec_line() -> str:
    """The command that opens the history, as the autostart entry's: `py-abbr app --clip`
    with the RPM, this folder's py_abbr_app.py from the source."""
    from py_abbr_app import launcher

    return launcher("--clip")


def write_desktop(clip: bool) -> Path:
    """The hidden .desktop file that kglobalaccel starts on the shortcut of the history
    (Meta+V) or of the window (a "command" shortcut)."""
    from py_abbr_app import launcher

    path = CLIP_DESKTOP if clip else WINDOW_DESKTOP
    name, icon = (("py-abbr clipboard history", "edit-paste") if clip
                  else ("py-abbr window", "io.github.nivaca.AbbrApp"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"""[Desktop Entry]
Type=Application
Name={name}
Icon={icon}
Exec={launcher("--clip") if clip else launcher()}
NoDisplay=true
StartupNotify=false
X-KDE-GlobalAccel-CommandShortcut=true
""")
    return path


def write_clip_desktop() -> None:
    write_desktop(True)


def own_action(clip: bool) -> list[str]:
    """kglobalaccel's id of py-abbr's own shortcut: component, action, friendly names."""
    if clip:
        return OWN_ACTION
    return [WINDOW_DESKTOP.name, "_launch", "py-abbr window", "py-abbr window"]


def desktop_folders() -> list[Path]:
    """Where .desktop files are: the user's, those Flatpak exports (the Flatpak's menu
    entry) and the system's."""
    flatpak = Path("flatpak") / "exports" / "share" / "applications"
    return [APPLICATIONS, APPLICATIONS.parent / flatpak, Path("/var/lib") / flatpak,
            Path("/usr/share/applications")]


def runs_command(component: str, clip: bool) -> bool:
    """Whether the shortcut component (a .desktop file) runs `py-abbr app --clip` (clip)
    or `py-abbr app` (one made by hand in System Settings, say)."""
    if not component.endswith(".desktop"):
        return False
    for folder in desktop_folders():
        path = folder / component
        if path.exists():
            text = path.read_text(errors="replace")
            exec_ = re.search(r"^Exec=(.*)$", text, re.M)
            command = exec_[1] if exec_ else ""
            # "py-abbr app", la ruta de py_abbr_app.py, el Flatpak o la AppImage con app;
            # sin --hidden (el autoarranque)
            ours = re.search(r"py-abbr app\b|py_abbr_app\.py|nivaca\.AbbrApp app\b"
                             r"|py-abbr[^/ ]*\.AppImage\"? app\b", command)
            if not ours or "--hidden" in command:
                return False
            return ("--clip" in command) == clip
    return False


def opens_history(component: str) -> bool:
    return runs_command(component, True)


def same_command(clip: bool) -> list[str]:
    """The shortcut components that open the same thing: py-abbr's own, the menu entry,
    and the .desktop files made by hand."""
    found = [own_action(clip)[0]]
    names = sorted(p.name for p in APPLICATIONS.glob("*.desktop")) if APPLICATIONS.is_dir() else []
    for name in [MENU_ENTRY] + names:
        if name not in found and runs_command(name, clip):
            found.append(name)
    return found


def shortcut_of(plasma: "Plasma", clip: bool) -> int:
    """The key that opens the history (clip) or the window now, wherever it was set; 0
    when none does."""
    for component in same_command(clip):
        if keys := plasma.shortcut(component):
            return keys[0]
    return 0


def set_shortcut(plasma: "Plasma", clip: bool, key: int) -> list[str]:
    """Give key (0: none) to the history (clip) or the window. The other entries that
    open the same lose their keys, so there is only one. Returns the components that
    have key for something else: then nothing changes."""
    mine = same_command(clip)
    if key:
        others = [o for o in plasma.owners(key) if o.split("/")[0] not in mine]
        if others:
            return others
    for component in mine[1:]:  # las hechas a mano, sin teclas
        if plasma.shortcut(component):
            plasma.accel("setForeignShortcutKeys", [component, "_launch", "", ""], plasma.keys())
    write_desktop(clip)
    plasma.accel("doRegister", own_action(clip))
    plasma.accel("setForeignShortcutKeys", own_action(clip),
                 plasma.keys(key) if key else plasma.keys())
    return []


def session_plasma() -> "Plasma | None":
    """Plasma on the session bus, or None (another desktop, no D-Bus, or the tests)."""
    if os.environ.get("PY_ABBR_NO_PLASMA"):
        return None
    try:
        import dbus

        plasma = Plasma(dbus.SessionBus())
        return plasma if plasma.running() else None
    except Exception:  # sin dbus-python o sin bus
        return None


def set_history(value: str, path: Path | None = None) -> None:
    """Write history = value under [clipboard], keeping the rest of the file as it is."""
    path = path or CONFIG_FILE
    text = path.read_text() if path.exists() else ""
    line = f'history = "{value}"'
    section = re.search(r"^\[clipboard\][^\n]*\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
    if section is None:
        text = text.rstrip("\n") + f"\n\n[clipboard]\n{line}\n"
    else:
        body = section[1]
        if re.search(r"^history\s*=", body, re.M):
            body = re.sub(r'^history\s*=\s*"[^"\n]*"', line, body, count=1, flags=re.M)
        else:
            body = line + "\n" + body
        text = text[:section.start(1)] + body + text[section.end(1):]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class Plasma:
    """The two D-Bus services of Plasma used here (bus is a dbus.SessionBus)."""

    def __init__(self, bus):
        import dbus

        self.dbus = dbus
        self.bus = bus

    def running(self) -> bool:
        return bool(self.bus.name_has_owner("org.kde.plasmashell")
                    and self.bus.name_has_owner("org.kde.kglobalaccel"))

    def evaluate(self, script: str) -> str:
        shell = self.bus.get_object("org.kde.plasmashell", "/PlasmaShell")
        return str(shell.evaluateScript(script, dbus_interface="org.kde.PlasmaShell"))

    def accel(self, method: str, *args):
        obj = self.bus.get_object("org.kde.kglobalaccel", "/kglobalaccel")
        return getattr(obj, method)(*args, dbus_interface="org.kde.KGlobalAccel")

    def keys(self, *keys: int):
        """A list of key sequences, as setForeignShortcutKeys takes it (a(ai))."""
        d = self.dbus
        # cada combinación son cuatro teclas seguidas (QKeySequence); aquí, una sola
        return d.Array([d.Struct((d.Array([k, 0, 0, 0], signature="i"),), signature="ai")
                        for k in keys], signature="(ai)")

    def klipper_running(self) -> bool:
        from py_abbr_desktop import klipper_running

        return klipper_running(self.bus)

    def shortcut(self, component: str) -> list[int]:
        """The keys of the _launch action of component (none if it has no shortcut)."""
        keys = self.accel("shortcut", [component, "_launch", "", ""])
        return [int(k) for k in keys if int(k)]

    def owners(self, key: int) -> list[str]:
        """The components that have key now (kglobalaccel's getGlobalShortcutsByKey)."""
        return [f"{str(s[2])}/{str(s[0])}" for s in self.accel("getGlobalShortcutsByKey", key)]


def replace_klipper(plasma: "Plasma | None", autostart) -> list[str]:
    """Do the four steps; what was done, a line each (also what couldn't be)."""
    done = []
    set_history("own")
    done.append('[clipboard] history = "own": py-abbr keeps the clipboard history')
    autostart(True)
    done.append("the window starts with the session (it keeps the history)")
    if plasma is None or not plasma.running():
        done.append("no Plasma session: Klipper and Meta+V were left as they are")
        return done
    changed = plasma.evaluate(tray_script(False)).strip()
    done.append("the Clipboard (Klipper) is off in the system tray" if changed not in ("", "0")
                else "the Clipboard was already off in the system tray")
    # Meta+V: Klipper lo suelta; py-abbr lo toma si nadie más lo tiene
    plasma.accel("setForeignShortcutKeys", KLIPPER_ACTION, plasma.keys())
    write_clip_desktop()
    plasma.accel("doRegister", OWN_ACTION)
    others = [o for o in plasma.owners(META_V)
              if not o.startswith(CLIP_DESKTOP.name + "/")]
    if not others:
        plasma.accel("setForeignShortcutKeys", OWN_ACTION, plasma.keys(META_V))
        done.append("Meta+V opens the clipboard history")
    elif all(opens_history(o.split("/")[0]) for o in others):
        done.append(f"Meta+V already opens the clipboard history ({', '.join(others)})")
    else:
        done.append(f"Meta+V is taken by {', '.join(others)}: give a key to \"py-abbr "
                    "clipboard history\" in System Settings, Shortcuts")
    done.append("log out and in again for Klipper to stop entirely")
    return done


def use_klipper(plasma: "Plasma | None") -> list[str]:
    """Undo replace_klipper: Klipper in the tray and on Meta+V again."""
    done = []
    set_history("klipper")
    done.append('[clipboard] history = "klipper": clip lists Klipper\'s history')
    if plasma is None or not plasma.running():
        done.append("no Plasma session: nothing else to change")
        return done
    changed = plasma.evaluate(tray_script(True)).strip()
    done.append("the Clipboard (Klipper) is on in the system tray" if changed not in ("", "0")
                else "the Clipboard was already on in the system tray")
    if CLIP_DESKTOP.exists():
        plasma.accel("setForeignShortcutKeys", OWN_ACTION, plasma.keys())
        plasma.accel("unRegister", OWN_ACTION)
        CLIP_DESKTOP.unlink()
    if not plasma.owners(META_V):
        plasma.accel("setForeignShortcutKeys", KLIPPER_ACTION, plasma.keys(META_V))
        done.append("Meta+V shows Klipper's history again")
    done.append("log out and in again if Klipper doesn't come back at once")
    return done


HINT_SHOWN = STATE_DIR / "klipper-hint-shown"  # the notice below, only once


def klipper_hint(bus, notify, marker: Path = HINT_SHOWN) -> bool:
    """Once: if Klipper keeps the clipboard too, say how to let py-abbr replace it (the
    RPM can't ask, as install.sh does). Whether it said so."""
    from py_abbr_desktop import klipper_running

    if marker.exists() or not klipper_running(bus):
        return False
    notify("Klipper keeps the clipboard too",
           "To let py-abbr's history replace it (and open it with Meta+V), run: "
           "py-abbr app --replace-klipper", "edit-paste")
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()
    return True


def main(replace: bool) -> int:
    """For py-abbr app --replace-klipper and --use-klipper."""
    import dbus

    from py_abbr_app import set_autostart

    try:
        plasma = Plasma(dbus.SessionBus())
    except dbus.DBusException:
        plasma = None
    try:
        lines = replace_klipper(plasma, set_autostart) if replace else use_klipper(plasma)
    except dbus.DBusException as e:
        print(f"py-abbr app: Plasma refused a change: {e.get_dbus_message()}", file=sys.stderr)
        return 1
    for line in lines:
        print("- " + line)
    return 0
