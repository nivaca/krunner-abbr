# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""El motor común: arma los resultados de una consulta y ejecuta el elegido.

Lo usan el runner de KRunner (py_abbr_krunner) y la aplicación independiente
(py_abbr_app). No sabe nada de KRunner: los resultados son tuplas con valores de
Python, y cada interfaz los convierte a lo suyo. Las tareas lentas van en hilos y vuelven
con GLib.idle_add, así que hace falta un bucle de GLib (el de Qt también sirve, porque en
Linux Qt usa el de GLib).
"""

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import NamedTuple

from gi.repository import GLib

from py_abbr_config import Config, Usage
from py_abbr_clipboard import History, describe, mark_pasting
from py_abbr_desktop import (debug, get_clipboard, get_clipboard_history, notify, open_url,
                                  paste_clipboard, set_clipboard, set_clipboard_image)
from py_abbr_filters import (FILTERS, deaccent, markdown_to_html, one_line,
                                  parse_filter_chain, preview)
from py_abbr_match import (BUILTIN_ID, BUILTINS, CASE_ID, CASE_WORD, CHAR_ID, CHAR_WORD,
                           EMOJI_WORD,
                           CLIP_ID, CLIP_MAX,
                                CLIP_WORD, FILTER_ICON, FILTER_ID, HIGH, HIGHEST, LAZY_TIMEOUT, LOW,
                                PASTE_ID, PASTE_WORD,
                                apply_case, builtin_matches, case_icon, case_query, case_style,
                                case_variants, chain_pastes, chain_query, complete_chain,
                                closeness, fallback_matches, find_matches, keyword_alone,
                                match_reason, open_settings,
                                run_builtin, run_chain, split_paste, typed_key, word_query)
from py_abbr_i18n import language, tr
from py_abbr_host import host_cmd, which
from py_abbr_ai import AI_ICON, ask
from py_abbr_template import (asks_ai, collect_answers, expand, is_lazy, needs_input,
                              runs_command, split_cursor)

# buttons on each match: id -> (text, icon)
ACTIONS = {
    "template": ("Copy the template instead of the expansion", "text-x-generic"),
    "edit": ("Edit this abbreviation", "document-edit"),
}
EMOJI_ICON = "preferences-desktop-emoticons"
CMD_CACHE_S = 10.0  # s that the window keeps what a {cmd:…} gave, while one types
PASTE_DELAY = 0.35  # seconds for KRunner to close and the previous window to get focus
RESTORE_AFTER_MS = 500  # after pasting, the program has read the clipboard: put it back
WINDOW_CACHE = Path.home() / ".cache" / "py-abbr"
# el script de KWin devuelve la ventana activa llamando a ReportWindow por D-Bus
WINDOW_JS = """const w = workspace.activeWindow;
callDBus("{service}", "{path}", "{iface}", "ReportWindow",
         w ? w.resourceClass + "|" + w.desktopFileName : "");
"""

# se queda cargado: dice cada ventana que toma el foco, salvo KRunner y las de py-abbr
FOCUS_JS = """const skip = ["krunner", "org.kde.krunner", "plasmashell", "org.kde.plasmashell",
              "py-abbr", "py-abbr-settings", "io.github.nivaca.abbrapp"];
function report(w) {{
    if (!w || w.specialWindow) return;
    const cls = (w.resourceClass || "").toLowerCase();
    const app = (w.desktopFileName || "").toLowerCase();
    if (skip.indexOf(cls) >= 0 || skip.indexOf(app) >= 0) return;
    callDBus("{service}", "{path}", "{iface}", "ReportFocus", cls + "|" + app);
}}
workspace.windowActivated.connect(report);
report(workspace.activeWindow);
"""


class Result(NamedTuple):
    """One line of the results. props has subtext, category (the group shown), actions
    (ids of ACTIONS), and multiline and urls when they apply."""
    id: str
    title: str
    icon: str
    category: int
    relevance: float
    props: dict


def kwin_script(name: str, source: str) -> bool:
    """Load and run a KWin script (Plasma); False where there is no KWin.

    The script is written to WINDOW_CACHE/name.js, and a script loaded before with the
    same name is unloaded first.
    """
    try:
        import dbus

        bus = dbus.SessionBus()
        if not bus.name_has_owner("org.kde.KWin"):
            return False
        path = WINDOW_CACHE / f"{name}.js"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        scripting = dbus.Interface(bus.get_object("org.kde.KWin", "/Scripting"),
                                   "org.kde.kwin.Scripting")
        scripting.unloadScript(name)
        # loadScript tiene dos formas: sin la firma, dbus-python elige la de un argumento
        script_id = scripting.loadScript(str(path), name, signature="ss")
        dbus.Interface(bus.get_object("org.kde.KWin", f"/Scripting/Script{script_id}"),
                       "org.kde.kwin.Script").run()
        return True
    except Exception as e:
        print(f"KWin script {name}: {e}", file=sys.stderr)
        return False


def kwin_unload(name: str) -> None:
    """Unload the KWin script name, if KWin is there and has it."""
    try:
        import dbus

        bus = dbus.SessionBus()
        if bus.name_has_owner("org.kde.KWin"):
            dbus.Interface(bus.get_object("org.kde.KWin", "/Scripting"),
                           "org.kde.kwin.Scripting").unloadScript(name)
    except Exception:
        pass


def notify_copied(abbr: dict, text: str, verb: str = "Copied") -> None:
    body = one_line(text, 300) if text.strip() else abbr.get("description", "")
    notify(tr(verb + " “{}”").format(abbr["key"]), body, abbr.get("icon", "edit-paste"))


def x11_window() -> list[str]:
    """Clases (en minúsculas) de la ventana activa en X11, con xprop; [] si no se sabe."""
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or not which("xprop"):
        return []
    try:
        root = subprocess.run(host_cmd(["xprop", "-root", "_NET_ACTIVE_WINDOW"]), capture_output=True,
                              text=True, timeout=1).stdout
        m = re.search(r"window id # (0x[0-9a-f]+)", root)
        if not m:
            return []
        out = subprocess.run(host_cmd(["xprop", "-id", m[1], "WM_CLASS"]), capture_output=True,
                             text=True, timeout=1).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    # WM_CLASS(STRING) = "konsole", "konsole"
    return [c.lower() for c in re.findall(r'"([^"]*)"', out) if c]


class Engine:
    """Results for a query, and what Enter does with them.

    service and path name the D-Bus object of the front end, which must export a
    ReportWindow(s) method (interface = service) that calls report_window: KWin's script
    answers there with the focused window.
    """

    def __init__(self, cfg: Config, usage: Usage, service: str, path: str,
                 iface: str | None = None):
        self.cfg, self.usage = cfg, usage
        # the D-Bus name, object and interface of ReportWindow (the interface is the
        # name, but for a window started with --no-tray, which has a name of its own)
        self.service, self.path, self.iface = service, path, iface or service
        self.busy = 0  # pastes and lazy expansions not finished yet
        self.history = History()  # py-abbr's clipboard history ([clipboard] history = "own")
        # expansions shown in the last query, so Run copies exactly what was displayed
        self.shown: dict[str, str] = {}
        # la ventana pone aquí cómo calcular aparte lo que corre órdenes ({cmd:…}), para
        # no esperarlas mientras se escribe; KRunner no (cada consulta es una llamada)
        self.defer = None
        # what the commands gave: (match id, clipboard) -> (time, ok, text)
        self.cmd_cache: dict[tuple[str, str], tuple[float, bool, str]] = {}
        # waiting for report_window: all get the same answer (a paste, copies…)
        self.window_callbacks: list = []
        # la ventana pone aquí su [window] paste_delay; KRunner usa PASTE_DELAY
        self.paste_delay = PASTE_DELAY
        self._clipboard: str | None = None  # leído una sola vez por consulta
        # un nombre por interfaz, para que el runner y la aplicación no se pisen
        self.window_script_name = f"py-abbr-active-window-{path.strip('/') or 'x'}"
        self.window_script = WINDOW_CACHE / f"{self.window_script_name}.js"
        # the program where one writes (for `apps`), as the focus script says; None: unknown
        self.focus_apps: list[str] | None = None
        self.focus_script = ""  # its name, once loaded

    @staticmethod
    def display(text: str) -> tuple[str, dict]:
        """(title, extra properties) for a result whose text is text."""
        title, multiline = preview(text)
        props = {"multiline": True} if multiline else {}
        if re.fullmatch(r"(https?|ftp|file)://\S+", text.strip()):
            props["urls"] = [text.strip()]  # can be dragged
        return title, props

    @staticmethod
    def pasting(result: tuple) -> tuple:
        """result, made to paste on Enter (its id gets PASTE_ID; run takes it off)."""
        match_id, title, icon, category, relevance, props = result
        if match_id.startswith(PASTE_ID):
            return result
        props = {**props, "subtext": " · ".join(filter(None, [props.get("subtext"),
                                                              tr("Enter pastes")]))}
        return PASTE_ID + match_id, title, icon, category, relevance, props

    def clipboard(self) -> str:
        """The clipboard, read once per query: before, every {clipboard} and every
        clipboard filter asked Klipper again (41 times for the full list)."""
        if self._clipboard is None:
            self._clipboard = get_clipboard()
        return self._clipboard

    def match(self, query: str) -> list[Result]:
        """The results of query, in no particular order."""
        self.cfg.reload_if_changed()
        self.watch_focus()  # only does something the first time `apps` appears
        self.shown = {}
        self._clipboard = None  # la próxima consulta lo lee otra vez
        query, paste = split_paste(self.cfg, query)
        results = []
        for word, category in builtin_matches(self.cfg, query):
            title, subtext, icon = BUILTINS[word]
            title, subtext = tr(title), tr(subtext)
            results.append((
                BUILTIN_ID + word, title, icon, category,
                1.0 if category == HIGHEST else 0.4,
                {"subtext": subtext, "category": "py-abbr", "actions": []},
            ))
        case_text = case_query(self.cfg, query)
        if case_text is not None:
            results.extend(self.case_results(case_text))
        chain = chain_query(self.cfg, query)
        if chain is not None:
            results.extend(self.chain_results(*chain))
        clip_search = word_query(self.cfg, query, CLIP_WORD)
        if clip_search is not None:
            results.extend(self.clip_results(clip_search))
        char_search = word_query(self.cfg, query, CHAR_WORD)
        if char_search is not None:
            results.extend(self.char_results(char_search))
        emoji_search = word_query(self.cfg, query, EMOJI_WORD)
        if emoji_search is not None:
            results.extend(self.emoji_results(emoji_search))
            char_search = emoji_search  # lo mismo: solo emojis, sin abreviaturas
        # "clip …" is the clipboard history only: abbreviations that mention the
        # clipboard in their description would only get in the way there (and so "char")
        matches = [] if clip_search is not None or char_search is not None else \
            find_matches(self.cfg, query, self.clipboard(), self.focus_apps)
        # nada coincide: las abreviaturas de reserva, con todo lo escrito como su texto
        fallback = not matches and not results and clip_search is None and char_search is None
        if fallback:
            matches = fallback_matches(self.cfg, query)
        scores = {a["key"]: self.usage.score(a["key"]) if self.cfg.rank_by_use else 0.0
                  for a, _, _ in matches}
        top = max(scores.values(), default=0.0) or 1.0
        typed = typed_key(self.cfg, query)
        # the keyword alone asks for the list: put it above other runners' results
        listing = keyword_alone(self.cfg, query)
        for abbr, arg, category in matches:
            style = case_style(typed) if abbr.get("propagate_case") and category == HIGHEST else ""
            match_id = f"{abbr['key']}\x1f{arg}\x1f{style}"
            # within a category, used more and more recently ranks higher
            relevance = {HIGHEST: 1.0, HIGH: 0.8, LOW: 0.5}.get(category, 0.3) \
                + 0.09 * scores[abbr["key"]] / top * (category != HIGHEST) \
                + 0.04 * closeness(typed, abbr) * (category != HIGHEST)
            opens = abbr.get("action") == "open"
            buttons = ["template", "edit"]
            group = abbr.get("group") or "py-abbr"
            note = tr("matches the clipboard") + " · " if category == HIGH else ""
            shown_category = {HIGH: HIGHEST, LOW: HIGH}[category] if listing else category
            # the name, and why it matched when the name doesn't show it (alias, typo…)
            reason = tr("nothing else matches") if fallback else \
                match_reason(self.cfg, abbr, query)
            name = " · ".join(filter(None, [abbr["key"], reason]))
            # para la ventana, las partes por separado (KRunner usa subtext entero); "en la
            # descripción" ya se ve en negrita, y no se repite en cada fila
            parts = {"name": abbr["key"], "note": note.removesuffix(" · "),
                     "reason": "" if reason == tr("found in the description") else reason}
            if is_lazy(abbr):  # computed in run: slow commands, or prompts for input
                label = abbr.get("description") or one_line(abbr.get("ai") or abbr["text"], 200)
                hint = tr("press Enter, then fill in the prompt" if needs_input(abbr["text"])
                          else "press Enter to open" if opens
                          else "press Enter to ask Claude" if abbr.get("ai")
                          else "press Enter to run and copy")
                if last := self.usage.last_result(abbr["key"]):
                    parts["about"] = tr("last: {}").format(one_line(last, 60))
                    hint = parts["about"] + f" · {hint}"
                results.append((
                    match_id, f"{label}: {arg}" if arg else label,
                    abbr.get("icon", AI_ICON if abbr.get("ai") else "system-run"),
                    shown_category, relevance,
                    {"subtext": f"{note}{name} · {hint}", "category": group,
                     "actions": buttons, **parts,
                     # what Enter does with it: the window says it in the line of keys
                     "kind": ("prompt" if needs_input(abbr["text"]) else "open" if opens
                              else "ai" if abbr.get("ai") else "run")},
                ))
                continue
            deferred = self.defer is not None and runs_command(abbr["text"])
            if deferred:
                key = (match_id, self.clipboard())
                cached = self.cmd_cache.get(key)
                if cached is None or time.monotonic() - cached[0] > CMD_CACHE_S:
                    # aparte: la fila dice que corre, y vuelve cuando la orden termina
                    self.defer(key, self.computer(abbr, arg, style, key[1]))
                    results.append((
                        match_id, tr("Running…"), abbr.get("icon", "system-run"),
                        shown_category, relevance,
                        {"subtext": f"{note}{name}", "category": group, "actions": buttons,
                         **parts, "pending": True},
                    ))
                    continue
            try:
                if deferred:
                    ok, text = cached[1], cached[2]
                    if not ok:
                        raise RuntimeError(text)
                else:
                    text = apply_case(expand(abbr["text"], arg, self.cfg.cmd_timeout,
                                             self.clipboard(), keep_cursor=True), style)
            except Exception as e:
                results.append((
                    match_id, f"{abbr['key']}: {e}", "dialog-error", shown_category, 0.1,
                    {"subtext": tr("abbreviation error"), "category": group, "actions": ["edit"]},
                ))
                continue
            self.shown[match_id] = text
            about = abbr.get("description") or tr("open" if opens else "copy to clipboard")
            subtext = f"{note}{name} · {about}" + (" · " + tr("Enter opens it") if opens else "")
            title, extra = self.display(split_cursor(text)[0])
            results.append((
                match_id, title,
                abbr.get("icon", "internet-web-browser" if opens else "edit-paste"), shown_category,
                relevance, {"subtext": subtext, "category": group, "actions": buttons, **extra,
                            **parts, "about": about, "kind": "open" if opens else ""},
            ))
        if paste:
            results = [self.pasting(r) for r in results]
        return [Result(*r) for r in results]

    def computer(self, abbr: dict, arg: str, style: str, clipboard: str):
        """What the window runs in another thread: the expansion, as (ok, text)."""
        def compute() -> tuple[bool, str]:
            try:
                return True, apply_case(expand(abbr["text"], arg, self.cfg.cmd_timeout,
                                               clipboard, keep_cursor=True), style)
            except Exception as e:  # shown as the error of the abbreviation
                return False, str(e) or type(e).__name__
        return compute

    def char_results(self, text: str) -> list:
        """The characters whose Unicode name has the words of text."""
        from py_abbr_chars import describe, search

        category = tr("Characters")
        found = search(text)
        if not found:
            hint = ("Type the name of a character after “char”: alpha, e acute, em dash…"
                    if not text.strip() else "No character has that name")
            return [(CHAR_ID, tr(hint), "accessories-character-map", HIGHEST, 1.0,
                     {"subtext": tr("Unicode names, in English; or a code: U+00E9"),
                      "category": category, "actions": []})]
        results = []
        for i, ch in enumerate(found):
            match_id = CHAR_ID + ch
            self.shown[match_id] = ch
            results.append((match_id, ch, "accessories-character-map", HIGHEST,
                            1.0 - i * 0.001,
                            {"subtext": describe(ch), "category": category,
                             "actions": []}))
        return results

    def emoji_results(self, text: str) -> list:
        """The emoji whose names or keywords (CLDR, in English, the language of the
        interface and those of emoji_languages) have the words of text."""
        from py_abbr_emoji import label, languages_for, search, shown

        category = tr("Emoji")
        ui = language()
        found = search(text, languages_for(ui, self.cfg.emoji_languages))
        if not found:
            hint = ("Type a word after “emoji”: star, heart, smile, flag…"
                    if not text.strip() else "No emoji has that name")
            return [(CHAR_ID, tr(hint), EMOJI_ICON, HIGHEST, 1.0,
                     {"subtext": tr("names and keywords of Unicode (CLDR)"),
                      "category": category, "actions": []})]
        results = []
        for i, entry in enumerate(found):
            emoji = shown(entry.emoji)
            match_id = CHAR_ID + emoji  # Enter lo copia, como un carácter
            self.shown[match_id] = emoji
            name, keywords = label(entry, ui)
            results.append((match_id, f"{emoji}  {name}", EMOJI_ICON, HIGHEST,
                            1.0 - i * 0.001,
                            # la ventana dibuja el emoji mismo como icono
                            {"subtext": keywords or name, "category": category,
                             "actions": [], "glyph": emoji}))
        return results

    def case_results(self, text: str) -> list:
        """One match per case style of text, or of the clipboard if text is empty."""
        source = text or self.clipboard()
        if not source.strip():
            return [(CASE_ID, tr("Type some text after “case”, or copy some first"),
                     "format-text-capitalize", HIGHEST, 1.0,
                     {"subtext": tr("every case style of the text"),
                      "category": tr("Change case"),
                      "actions": []})]
        results = []
        for i, (name, result) in enumerate(case_variants(source)):
            match_id = f"{CASE_ID}{name}\x1f{text}"
            self.shown[match_id] = result
            subtext = f"{name} · {tr(FILTERS[name][3])}" + (
                "" if text else " · " + tr("from clipboard"))
            title, extra = self.display(result)
            results.append((
                match_id, title, case_icon(name), HIGHEST,
                1.0 - i * 0.01,  # keep CASE_FILTERS order
                {"subtext": subtext, "category": tr("Change case"), "actions": [], **extra},
            ))
        return results

    def chain_results(self, chain: str, text: str) -> list:
        """The typed filter chain applied to text or the clipboard, or its completions."""
        def hint(title: str, icon: str = FILTER_ICON) -> list:
            return [(FILTER_ID, title, icon, HIGHEST, 1.0,
                     {"subtext": tr("|filter|filter(args) [text]; without text, the clipboard"),
                      "category": tr("Filters"), "actions": []})]

        try:
            chains = complete_chain(chain)
        except ValueError as e:
            return hint(str(e), "dialog-error")
        source = text or self.clipboard()
        if not source.strip():
            return hint(tr("Type some text after the filters, or copy some first"))
        results = []
        for i, full in enumerate(chains):
            match_id = f"{FILTER_ID}{full}\x1f{text}"
            # what the chain does: its last filter, not counting |paste
            names = [n for n, _ in parse_filter_chain(full) if n != PASTE_WORD] or [PASTE_WORD]
            last = tr(FILTERS[names[-1]][3])
            subtext = f"{full} · {last}" + ("" if text else " · " + tr("from clipboard"))
            extra = {}
            if "|sh" in full:  # never run shell commands while typing
                title, icon = tr("Press Enter to run the shell command"), "system-run"
            elif "|ai" in full:  # nor send the text out
                title, icon = tr("Press Enter to ask Claude"), AI_ICON
            else:
                try:
                    result = run_chain(full, source)
                except Exception as e:
                    title, icon = str(e) or type(e).__name__, "dialog-error"
                    results.append((FILTER_ID, title, icon, HIGHEST, 0.9 - i * 0.001,
                                    {"subtext": subtext, "category": "Filters", "actions": []}))
                    continue
                self.shown[match_id] = result
                title, extra = self.display(result)
                title, icon = title or tr("(empty)"), FILTER_ICON
            result = (
                match_id, title, icon, HIGHEST, 1.0 - i * 0.001,  # keep FILTERS order
                {"subtext": subtext, "category": "Filters", "actions": [], **extra},
            )
            results.append(self.pasting(result) if chain_pastes(full) else result)
        return results

    def clip_results(self, search: str) -> list:
        """The clipboard history, filtered by search (ignoring case and accents)."""
        if self.cfg.clipboard["history"] == "own":
            return self.own_clip_results(search)
        want = deaccent(search).lower()
        results = []
        for pos, text in enumerate(get_clipboard_history(), 1):
            if not text.strip() or want not in deaccent(text).lower():
                continue
            match_id = f"{CLIP_ID}{pos}"
            self.shown[match_id] = text
            lines = text.count("\n") + 1
            subtext = tr("current clipboard") if pos == 1 else tr("#{} in the history").format(pos)
            if lines > 1:
                subtext += " · " + tr("{} lines").format(lines)
            title, extra = self.display(text)
            results.append((
                match_id, title, "klipper", HIGHEST, 1.0 - pos * 0.001,
                {"subtext": subtext, "category": tr("Clipboard history"), "actions": [], **extra},
            ))
            if len(results) == CLIP_MAX:
                break
        if not results:
            results.append((CLIP_ID, tr("No clipboard history matches" if search
                                        else "The clipboard history is empty"),
                            "klipper", HIGHEST, 1.0,
                            {"subtext": "clip [search]", "category": tr("Clipboard history"),
                             "actions": []}))
        return results

    @staticmethod
    def when_where(item: dict) -> str:
        """"copied 5 min ago in kate": when an entry was copied last, and from where."""
        seconds = max(0.0, time.time() - (item.get("used") or 0))
        if seconds < 60:
            when = tr("copied just now")
        elif seconds < 3600:
            when = tr("copied {} min ago").format(int(seconds // 60))
        elif seconds < 86400:
            when = tr("copied {} h ago").format(int(seconds // 3600))
        elif seconds < 2 * 86400:
            when = tr("copied yesterday")
        else:
            when = tr("copied {} days ago").format(int(seconds // 86400))
        return tr("{} in {}").format(when, item["app"]) if item.get("app") else when

    def own_clip_results(self, search: str) -> list:
        """py-abbr's own history: the pinned entries first, then the newest."""
        results = []
        for pos, item in enumerate(self.history.items(search, CLIP_MAX), 1):
            match_id = f"{CLIP_ID}h{item['id']}"
            notes = [tr("pinned")] if item["pinned"] else []
            props = {"category": tr("Clipboard history"), "actions": [], "pinned": item["pinned"]}
            if item["kind"] == "image":
                title, icon = describe(item), "image-x-generic"
                props["image"] = str(self.history.image_path(item))
            else:
                self.shown[match_id] = item["text"]
                title, extra = self.display(item["text"])
                props.update(extra)
                icon = "edit-paste"
                lines = item["text"].count("\n") + 1
                if lines > 1:
                    notes.append(tr("{} lines").format(lines))
            if pos == 1 and not item["pinned"]:
                notes.insert(0, tr("current clipboard"))
            if item.get("source") == "primary":
                notes.append(tr("selection"))
            if item.get("note"):  # la nota de quien la escribió, primero
                notes.insert(0, item["note"])
            notes.append(self.when_where(item))
            props["subtext"] = " · ".join(notes)
            results.append((match_id, title, icon, HIGHEST, 1.0 - pos * 0.001, props))
        if not results:
            results.append((CLIP_ID, tr("No clipboard history matches" if search
                                        else "The clipboard history is empty"),
                            "edit-paste", HIGHEST, 1.0,
                            {"subtext": "clip [search]", "category": tr("Clipboard history"),
                             "actions": []}))
        return results

    def history_item(self, match_id: str) -> dict | None:
        """The entry of py-abbr's history that match_id shows (None for other results)."""
        bare = match_id.removeprefix(PASTE_ID)
        if not bare.startswith(CLIP_ID + "h"):
            return None
        try:
            return self.history.get(int(bare[len(CLIP_ID) + 1:]))
        except ValueError:
            return None

    def pin(self, match_id: str) -> bool:
        """Pin or unpin an entry of the history; whether it is pinned now."""
        item = self.history_item(match_id)
        if item is None:
            return False
        self.history.pin(item["id"], not item["pinned"])
        return not item["pinned"]

    def forget(self, match_id: str) -> bool:
        """Delete an entry of the history; whether there was one."""
        item = self.history_item(match_id)
        if item is not None:
            self.history.delete(item["id"])
        return item is not None

    def deliver_image(self, path: str, mime: str, paste: bool) -> None:
        """Copy a picture of the history, and paste it if asked (with Ctrl+V)."""
        set_clipboard_image(path, mime)
        if not paste:
            return

        def work():
            time.sleep(0.05)
            try:
                paste_clipboard("ctrl+v")
                error = None
            except Exception as e:
                error = e
            GLib.idle_add(done, error)

        def done(error):
            self.busy -= 1
            if error is not None:
                notify(tr("Copied, but could not paste"), str(error), "dialog-warning")
            return False

        self.busy += 1
        GLib.timeout_add(int(self.paste_delay * 1000),
                         lambda: threading.Thread(target=work, daemon=True).start() and False)

    def drag_payload(self, match_id: str) -> dict | None:
        """What dragging a result carries: text, and html, url or image (a file) when it
        has them; None for what has nothing to drag yet (hints, commands, results
        computed only on Enter)."""
        bare = match_id.removeprefix(PASTE_ID)
        if not bare or bare.startswith(BUILTIN_ID):
            return None
        if bare.startswith(CLIP_ID + "h"):  # el historial propio: texto o imagen
            item = self.history_item(bare)
            if item is None:
                return None
            if item["kind"] == "image":
                return {"text": "", "image": str(self.history.image_path(item)),
                        "mime": item["mime"]}
            return {"text": item["text"]}
        if bare.startswith((CASE_ID, CLIP_ID, FILTER_ID, CHAR_ID)):
            text = self.shown.get(bare)
            return {"text": text} if text else None
        key = bare.split("\x1f", 1)[0]
        abbr = self.cfg.abbrs.get(key.lower())
        text = self.shown.get(bare)
        if abbr is None or text is None or is_lazy(abbr):
            return None
        text = split_cursor(text)[0]
        payload = {"text": text, "key": abbr["key"]}
        fmt = abbr.get("format", "")
        if fmt in ("markdown", "html"):
            payload["html"] = markdown_to_html(text) if fmt == "markdown" else text
        if abbr.get("action") == "open":  # una dirección: se suelta como enlace
            payload["url"] = text.strip()
        return payload

    def run(self, match_id: str, action_id: str = "", plain: bool = False) -> None:
        """Enter copies; it also pastes when the query had |paste. plain: a formatted
        abbreviation goes as plain text."""
        paste = match_id.startswith(PASTE_ID)
        match_id = match_id.removeprefix(PASTE_ID)
        if match_id.startswith(BUILTIN_ID):
            run_builtin(self.cfg, match_id[len(BUILTIN_ID):])
            return
        if match_id.startswith(CASE_ID):
            name, sep, typed = match_id[len(CASE_ID):].partition("\x1f")
            if not sep or name not in FILTERS:
                return  # the "copy some text first" hint
            text = self.shown.get(match_id)
            if text is None:  # stale id: recompute
                text = FILTERS[name][0](typed or get_clipboard())
            self.deliver({"key": f"{CASE_WORD} {name}", "icon": case_icon(name)}, text, paste)
            return
        if match_id.startswith(CHAR_ID):
            ch = match_id[len(CHAR_ID):]
            if ch:  # (sin carácter: la nota de "escriba un nombre")
                self.deliver({"key": CHAR_WORD, "icon": "accessories-character-map"},
                             ch, paste)
            return
        if match_id.startswith(CLIP_ID + "h"):  # py-abbr's own history
            item = self.history_item(match_id)
            if item is None:
                return
            if item["kind"] == "image":
                self.deliver_image(self.history.image_path(item), item["mime"], paste)
            else:
                self.deliver({"key": "clipboard history", "icon": "edit-paste"},
                             item["text"], paste)
            return
        if match_id.startswith(CLIP_ID):
            text = self.shown.get(match_id)
            if text is not None:  # copying makes it the current clipboard entry again
                self.deliver({"key": "clipboard history", "icon": "klipper"}, text, paste)
            return
        if match_id.startswith(FILTER_ID):
            chain, sep, typed = match_id[len(FILTER_ID):].partition("\x1f")
            if not sep:
                return  # a hint or an error
            text = self.shown.get(match_id)
            if text is None:  # shell commands, or a stale id
                self.run_chain_lazy(chain, typed or get_clipboard(), paste)
                return
            self.deliver({"key": chain, "icon": FILTER_ICON}, text, paste)
            return
        key, arg, style = (match_id.split("\x1f", 2) + ["", ""])[:3]
        abbr = self.cfg.abbrs.get(key.lower())
        if action_id == "edit":
            open_settings(abbr["key"] if abbr else key)
            return
        if action_id == "template" and abbr is not None:
            set_clipboard(abbr["text"])
            if self.cfg.notify:
                notify(tr("Copied the template of “{}”").format(abbr["key"]),
                       one_line(abbr["text"], 300),
                       abbr.get("icon", "edit-copy"))
            return
        text = self.shown.get(match_id)
        if abbr is None and text is None:
            return
        if abbr is not None and is_lazy(abbr):
            self.run_lazy(abbr, arg, paste, style)
            return
        if text is None:  # stale id: recompute
            try:
                text = apply_case(expand(abbr["text"], arg, self.cfg.cmd_timeout, keep_cursor=True),
                                  style)
            except Exception as e:
                notify(tr("“{}” failed").format(abbr["key"]), str(e), "dialog-error")
                return
        self.deliver(abbr or {"key": key}, text, paste, plain=plain)

    def deliver(self, abbr: dict, text: str, paste: bool, always_notify: bool = False,
                plain: bool = False):
        """Copy text, then paste it into the previous window if asked.

        Formatted abbreviations are copied as HTML, except into terminals. Pasting
        uses the keys configured for the window that gets the focus back, then moves
        the cursor to {cursor}.
        """
        text, back = split_cursor(text)
        if "text" in abbr:  # a configured abbreviation, not a case/filter/history result
            # lazy ones keep their result, to show it next time
            self.usage.record(abbr["key"], text if is_lazy(abbr) else None)
        if abbr.get("action") == "open":
            open_url(text)
            return
        fmt = "" if plain else abbr.get("format", "")
        html_text = markdown_to_html(text) if fmt == "markdown" else \
            text if fmt == "html" else None
        if not paste:
            set_clipboard(text, html_text)
            if self.cfg.notify or always_notify:
                notify_copied(abbr, text)
            return

        # what was on the clipboard, to put back after pasting (not for an entry of the
        # history: pasting one makes it the clipboard again, on purpose)
        restore = self.cfg.restore_clipboard and abbr.get("key") != "clipboard history"
        before: dict = {}

        def with_window(apps: list[str]):
            keys = next((self.cfg.paste_keys[a] for a in apps if a in self.cfg.paste_keys), "ctrl+v")
            debug(f"paste: window {apps or 'unknown'} -> {keys}")
            rich = html_text is not None and keys == "ctrl+v"  # terminals get plain text
            if restore:
                before.update(self.clipboard_now())
                mark_pasting(text, html_text if rich else None)  # the history skips it
            set_clipboard(text, html_text if rich else None)
            threading.Thread(target=work, args=(keys, 0 if rich else back),
                             daemon=True).start()

        def put_back():
            try:
                if before.get("image"):
                    set_clipboard_image(before["image"], before["mime"])
                elif before.get("text"):
                    set_clipboard(before["text"])
            except Exception as e:
                print(f"clipboard not put back: {e}", file=sys.stderr)
            self.busy -= 1
            return False

        def work(keys: str, back: int):
            time.sleep(0.05)  # let the clipboard owner settle
            try:
                paste_clipboard(keys, back)
                error = None
            except Exception as e:
                error = e
            GLib.idle_add(done, error)

        def done(error):
            self.busy -= 1
            if error is None and before:
                self.busy += 1  # until put_back()
                GLib.timeout_add(RESTORE_AFTER_MS, put_back)
            if error is not None:
                notify(tr("Copied, but could not paste"), str(error), "dialog-warning")
            elif self.cfg.notify or always_notify:
                notify_copied(abbr, text, "Pasted")
            return False

        # wait for the launcher to close, so the previous window has the focus again
        self.busy += 1  # until done(): the program must not end before it pastes
        GLib.timeout_add(int(self.paste_delay * 1000), lambda: self.active_window(with_window))

    def clipboard_now(self) -> dict:
        """What is on the clipboard now, to put it back: {"text": …}, or the picture of
        py-abbr's history ({"image": path, "mime": …}) when there is no text; {} if empty."""
        text = get_clipboard()
        if text:
            return {"text": text}
        if self.cfg.clipboard["history"] == "own":
            item = self.history.newest()
            if item is not None and item["kind"] == "image":
                return {"image": str(self.history.image_path(item)), "mime": item["mime"]}
        return {}

    def active_window(self, callback) -> bool:
        """Find the focused window; callback gets its lowercase app ids ([] if unknown).

        KWin answers through a script that calls ReportWindow; elsewhere xprop works on
        X11, and on other Wayland desktops nobody tells (Ctrl+V is used).
        """
        def finish(apps: list[str]) -> bool:
            if callback in self.window_callbacks:  # no answer came: [] for all
                self.answer_window(apps)
            return False

        asked = bool(self.window_callbacks)
        self.window_callbacks.append(callback)
        if asked:  # KWin was asked already: its answer will do for this one too
            return False
        try:
            import dbus

            bus = dbus.SessionBus()
            # sin KWin no hay a quién preguntar: X11 o nada
            if not bus.name_has_owner("org.kde.KWin"):
                finish(x11_window())
                return False
            self.window_script.parent.mkdir(parents=True, exist_ok=True)
            self.window_script.write_text(WINDOW_JS.format(service=self.service, path=self.path, iface=self.iface))
            scripting = dbus.Interface(bus.get_object("org.kde.KWin", "/Scripting"),
                                       "org.kde.kwin.Scripting")
            scripting.unloadScript(self.window_script_name)
            script_id = scripting.loadScript(str(self.window_script), self.window_script_name,
                                             signature="ss")
            dbus.Interface(bus.get_object("org.kde.KWin", f"/Scripting/Script{script_id}"),
                           "org.kde.kwin.Script").run()
            GLib.timeout_add(500, finish, [])  # no answer: paste with Ctrl+V
        except Exception as e:  # not KWin: paste with Ctrl+V
            print(f"active window unknown: {e}", file=sys.stderr)
            finish([])
        return False

    def idle(self) -> bool:
        """Nothing pending: no paste, no lazy expansion, no answer awaited from KWin."""
        return self.busy == 0 and not self.window_callbacks

    def watch_focus(self) -> bool:
        """Load the KWin script that tells which program has the focus, when some
        abbreviation has `apps` (once). Whether it is loaded."""
        if self.focus_script:
            return True
        if os.environ.get("PY_ABBR_NO_PLASMA") or not any(
                a.get("apps") for a in self.cfg.abbrs.values()):
            return False
        name = f"py-abbr-focus-{self.service}"
        if kwin_script(name, FOCUS_JS.format(service=self.service, path=self.path,
                                             iface=self.iface)):
            self.focus_script = name
        return bool(self.focus_script)

    def report_focus(self, ids: str) -> None:
        """What ReportFocus gets from the focus script: "class|desktop" of the window
        that took the focus."""
        self.focus_apps = [i for i in str(ids).lower().split("|") if i] or None

    def report_window(self, ids: str) -> None:
        """What the front end's ReportWindow gets from the KWin script: "class|desktop"."""
        try:
            import dbus

            dbus.Interface(dbus.SessionBus().get_object("org.kde.KWin", "/Scripting"),
                           "org.kde.kwin.Scripting").unloadScript(self.window_script_name)
        except Exception:
            pass
        self.answer_window([i.lower() for i in str(ids).split("|") if i])

    def answer_window(self, apps: list[str]) -> None:
        """Give apps to everyone who asked for the active window."""
        callbacks, self.window_callbacks = self.window_callbacks, []
        for callback in callbacks:
            callback(apps)

    def run_chain_lazy(self, chain: str, source: str, paste: bool):
        """Apply chain in a thread, so shell commands don't block the queries."""
        self.busy += 1  # until finish()
        if "|ai" in chain:
            notify(tr("Asking Claude…"), chain, AI_ICON)

        def work():
            try:
                text, error = run_chain(chain, source), None
            except Exception as e:
                text, error = None, e
            GLib.idle_add(finish, text, error)

        def finish(text, error):
            self.busy -= 1
            if error is not None:
                notify(tr("“{}” failed").format(chain), str(error), "dialog-error")
            else:  # always notify: the result wasn't shown
                self.deliver({"key": chain, "icon": FILTER_ICON}, text, paste,
                             always_notify=True)
            return False

        threading.Thread(target=work, daemon=True).start()

    def run_lazy(self, abbr: dict, arg: str, paste: bool = False, style: str = ""):
        """Expand in a thread so slow commands don't block the queries."""
        clipboard = get_clipboard()  # D-Bus calls stay on the main thread
        self.busy += 1  # until finish()
        if abbr.get("ai") or asks_ai(abbr["text"]):  # it can take a while: say so
            notify(tr("Asking Claude…"), abbr.get("description") or abbr["key"], AI_ICON)

        def work():
            try:
                answers = collect_answers(abbr["text"],
                                          title=f"py-abbr · {abbr['key']}")
                if answers is None:
                    text, error = None, None  # prompt cancelled: copy nothing
                else:
                    text = expand(abbr["text"], arg, LAZY_TIMEOUT, clipboard, answers,
                                  keep_cursor=True)
                    if abbr.get("ai"):  # lo expandido es lo que se le manda a Claude
                        text = ask(abbr["ai"], text)
                    text, error = apply_case(text, style), None
            except Exception as e:
                text, error = None, e
            GLib.idle_add(finish, text, error)

        def finish(text, error):
            self.busy -= 1
            if error is not None:
                notify(tr("“{}” failed").format(abbr["key"]), str(error), "dialog-error")
            elif text is None:
                pass  # cancelled
            elif not text.strip():
                notify(tr("“{}” produced no output").format(abbr["key"]),
                       tr("Nothing was copied."), "dialog-warning")
            else:  # always notify: the result wasn't shown
                self.deliver(abbr, text, paste, always_notify=True)
            return False

        threading.Thread(target=work, daemon=True).start()
