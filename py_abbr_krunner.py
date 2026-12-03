# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""The KRunner D-Bus service (org.kde.krunner1).

A thin adapter: the results and what Enter does come from py_abbr_engine.
"""

import os
import re

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop, threads_init
from gi.repository import GLib

from py_abbr_config import CONFIG_FILE, Config, Usage, ensure_config
from py_abbr_engine import ACTIONS, Engine
from py_abbr_host import IN_FLATPAK
from py_abbr_i18n import tr

# en Flatpak el nombre ha de empezar por el id de la aplicación (io.github.nivaca.AbbrApp)
SERVICE = "io.github.nivaca.AbbrApp.KRunner" if IN_FLATPAK else "io.github.nivaca.AbbrKRunner"
OBJPATH = "/runner"
IFACE = "org.kde.krunner1"


def no_nul(value):
    """D-Bus refuses a string with a NUL byte (|unbase64 can give one): it is shown as
    ␀; Enter still copies the text as it is."""
    return value.replace("\x00", NUL_SIGN) if isinstance(value, str) else value


NUL_SIGN = "\u2400"  # ␀


def to_dbus(result: tuple) -> tuple:
    """An engine result with its properties typed for D-Bus (a{sv})."""
    match_id, title, icon, category, relevance, props = result
    typed = {}
    for name, value in props.items():
        if isinstance(value, bool):
            typed[name] = dbus.Boolean(value)
        elif isinstance(value, list):  # las listas vacías también necesitan su tipo
            typed[name] = dbus.Array([no_nul(v) for v in value], signature="s")
        else:
            typed[name] = no_nul(value)
    return no_nul(match_id), no_nul(title), icon, category, relevance, typed


class Runner(dbus.service.Object):
    def __init__(self, cfg: Config, usage: Usage):
        threads_init()  # pasting talks to the portal from a thread
        DBusGMainLoop(set_as_default=True)
        # the Object keeps the BusName alive; storing it ourselves as self._name would be
        # clobbered by Object.__init__, releasing the name immediately
        super().__init__(dbus.service.BusName(SERVICE, dbus.SessionBus()), OBJPATH)
        self.engine = Engine(cfg, usage, SERVICE, OBJPATH)
        self.cfg = cfg
        cfg.reload_if_changed()
        self.engine.watch_focus()  # before the first query: KRunner has the focus then

    @dbus.service.method(IFACE, in_signature="s", out_signature="a(sssida{sv})")
    def Match(self, query: str):
        return [to_dbus(r) for r in self.engine.match(query)]

    @dbus.service.method(IFACE, out_signature="a(sss)")
    def Actions(self):
        return [(action_id, tr(text), icon) for action_id, (text, icon) in ACTIONS.items()]

    @dbus.service.method(IFACE, in_signature="ss")
    def Run(self, match_id: str, action_id: str):
        self.engine.run(match_id, action_id)

    @dbus.service.method(SERVICE, in_signature="s")
    def ReportFocus(self, ids: str):
        """The focus script: the window that took the focus, "class|desktop"."""
        self.engine.report_focus(ids)

    @dbus.service.method(SERVICE, in_signature="s")
    def ReportWindow(self, ids: str):
        """Called back by the KWin script with "resourceClass|desktopFileName"."""
        self.engine.report_window(ids)

    @dbus.service.method(IFACE)
    def Teardown(self):
        self.engine.shown = {}

    @dbus.service.method(IFACE, out_signature="a{sv}")
    def Config(self):
        """Only queries that start with the keyword reach the runner (API DBus2)."""
        self.cfg.reload_if_changed()
        trigger = self.cfg.prefix
        if not trigger:  # no keyword: every query can be an abbreviation
            return dbus.Dictionary({}, signature="sv")
        return dbus.Dictionary({"MatchRegex": "(?i)^" + re.escape(trigger),
                                "MinLetterCount": dbus.Int32(len(trigger))}, signature="sv")

    @dbus.service.method(IFACE, in_signature="s")
    def SetActivationToken(self, token: str):
        """Called just before Run: the windows that Run opens (settings, help, forms,
        browser) take it from the environment, so they come to the front on Wayland."""
        os.environ["XDG_ACTIVATION_TOKEN"] = token


def run() -> None:
    ensure_config()
    Runner(Config(CONFIG_FILE), Usage())
    GLib.MainLoop().run()
