# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""El historial del portapapeles propio de py-abbr, para no depender de Klipper.

Hay dos partes. History guarda lo copiado en una base SQLite (texto) y en archivos
(imágenes), en ~/.local/state/py-abbr: lo leen el runner de KRunner y la ventana. Watcher
mira el portapapeles y le pasa a History lo nuevo; corre en la aplicación residente.

Cómo se mira el portapapeles, aprendido de cliphist, CopyQ y wl-clipboard: en Wayland,
con `wl-paste --watch`, que usa el protocolo «data control» del compositor (KWin lo tiene)
y ve cada cambio sin tener el foco; donde el compositor no lo tiene (GNOME), y en X11, con
un ayudante que lee el portapapeles de X11 (XWayland, en GNOME), como hace CopyQ. Lo que
un gestor de contraseñas marca (x-kde-passwordManagerHint) no se guarda. Las ideas
tomadas de esos programas están en docs/THIRD-PARTY.md.
"""

import hashlib
import json
import math
import os
import re
import sqlite3
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

from py_abbr_config import STATE_DIR
from py_abbr_filters import deaccent
from py_abbr_host import host_cmd, which

HISTORY_FILE = STATE_DIR / "clipboard.sqlite3"
IMAGES_DIR = STATE_DIR / "clipboard-images"
HERE = Path(__file__).resolve().parent
XCB_HELPER = HERE / "py_abbr_clipwatch.py"

SECRET_TYPE = "x-kde-passwordManagerHint"  # set by password managers (KeePassXC…)
KLIPPER_RESTORE_TYPE = "application/x-kde-onlyReplaceEmpty"
TEXT_TYPES = ("text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING", "TEXT")
IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
               "image/gif": ".gif", "image/bmp": ".bmp"}
PRIMARY_MERGE_SECONDS = 5  # a selection that grows within this time replaces its entry
RESTORE_DELAY_MS = 400  # wait so: Klipper (or the next copy) may fill it first
SYNC_DELAY_MS = 300  # a selection that is still growing is synced only when it stops
# lo que py-abbr está pegando ahora: el historial no lo guarda (lo lee cualquier proceso)
PASTING_FILE = STATE_DIR / "pasting.json"
PASTING_SECONDS = 5.0
DAY = 86400.0


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def mark_pasting(*texts: str | None, path: Path | None = None) -> None:
    """Note that these texts go to the clipboard only to be pasted (for a few seconds)."""
    path = path or PASTING_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"until": time.time() + PASTING_SECONDS,
                                    "digests": [text_digest(t) for t in texts if t]}))
    except OSError:
        pass  # sin nota: se guarda, como antes


def being_pasted(text: str, path: Path | None = None) -> bool:
    """Whether text is what py-abbr is pasting now (see mark_pasting)."""
    try:
        note = json.loads((path or PASTING_FILE).read_text())
    except (OSError, ValueError):
        return False
    return time.time() < note.get("until", 0) and text_digest(text) in note.get("digests", [])


def ignored(text: str, patterns: list[str]) -> bool:
    """Whether text matches one of the regular expressions of [clipboard] ignore."""
    for pattern in patterns:
        try:
            if re.search(pattern, text):
                return True
        except re.error:  # ya se filtraron al leer la configuración; por si acaso
            continue
    return False


def image_size(data: bytes, mime: str) -> tuple[int, int] | None:
    """Width and height of a PNG or GIF from its header; None for other formats."""
    if mime == "image/png" and data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if mime == "image/gif" and data[:4] == b"GIF8" and len(data) >= 10:
        return struct.unpack("<HH", data[6:10])
    return None


# ------------------------------------------------------------------ the history


class History:
    """What was copied, newest first, the pinned entries before the rest."""

    def __init__(self, path: Path = HISTORY_FILE, images: Path = IMAGES_DIR):
        self.path, self.images = path, images

    def _db(self) -> sqlite3.Connection:
        """A connection of its own each time: the runner and the window read it at once."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY, kind TEXT NOT NULL, text TEXT, file TEXT, mime TEXT,
            digest TEXT UNIQUE NOT NULL, size INTEGER, width INTEGER, height INTEGER,
            source TEXT, created REAL, used REAL, pinned INTEGER DEFAULT 0)""")
        # columnas de la 4.4.0: el programa de donde se copió, y una nota
        have = {r["name"] for r in db.execute("PRAGMA table_info(items)")}
        for column in NEW_COLUMNS:
            if column not in have:
                db.execute(f"ALTER TABLE items ADD COLUMN {column} TEXT")
        return db

    @staticmethod
    def _digest(kind: str, data: bytes) -> str:
        return hashlib.sha256(kind.encode() + b"\0" + data).hexdigest()

    def add_text(self, text: str, source: str = "clipboard", max_items: int = 200,
                 max_bytes: int = 5_000_000, app: str | None = None) -> int | None:
        """Keep text (exactly as it was); the id, or None if it was not kept."""
        data = text.encode("utf-8", "surrogatepass")
        if not text.strip() or len(data) > max_bytes:
            return None
        now = time.time()
        with self._db() as db:
            # una selección que crece (se arrastra el ratón) reemplaza a la de recién
            if source == "primary":
                last = db.execute("SELECT * FROM items WHERE kind='text' AND source='primary' "
                                  "AND pinned=0 ORDER BY used DESC LIMIT 1").fetchone()
                if last and now - last["used"] < PRIMARY_MERGE_SECONDS and (
                        text.startswith(last["text"]) or text.endswith(last["text"])
                        or last["text"].startswith(text) or last["text"].endswith(text)):
                    db.execute("DELETE FROM items WHERE id=?", (last["id"],))
            return self._insert(db, "text", data, now, text=text, source=source,
                                max_items=max_items, app=app)

    def add_image(self, data: bytes, mime: str, source: str = "clipboard",
                  max_items: int = 200, max_bytes: int = 5_000_000,
                  app: str | None = None) -> int | None:
        """Keep a picture as a file; the id, or None if it was not kept."""
        if not data or len(data) > max_bytes or mime not in IMAGE_TYPES:
            return None
        digest = self._digest("image", data)
        self.images.mkdir(parents=True, exist_ok=True)
        name = digest[:32] + IMAGE_TYPES[mime]
        if not (self.images / name).exists():
            (self.images / name).write_bytes(data)
        width, height = image_size(data, mime) or (None, None)
        with self._db() as db:
            return self._insert(db, "image", data, time.time(), file=name, mime=mime,
                                source=source, max_items=max_items, width=width,
                                height=height, app=app)

    def _insert(self, db, kind, data, now, max_items, text=None, file=None, mime=None,
                source="clipboard", width=None, height=None, app=None) -> int:
        digest = self._digest(kind, data)
        row = db.execute("SELECT id FROM items WHERE digest=?", (digest,)).fetchone()
        if row:  # copied again: it goes back to the top (and says where from, now)
            db.execute("UPDATE items SET used=?, app=COALESCE(?, app) WHERE id=?",
                       (now, app, row["id"]))
            return row["id"]
        cursor = db.execute(
            "INSERT INTO items (kind, text, file, mime, digest, size, width, height, source,"
            " created, used, app) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (kind, text, file, mime, digest, len(data), width, height, source, now, now, app))
        self._trim(db, max_items)
        return cursor.lastrowid

    def _trim(self, db, max_items: int) -> None:
        """Drop the oldest entries beyond max_items; the pinned ones stay."""
        old = db.execute("SELECT id, file FROM items WHERE pinned=0 ORDER BY used DESC "
                         "LIMIT -1 OFFSET ?", (max_items,)).fetchall()
        for row in old:
            db.execute("DELETE FROM items WHERE id=?", (row["id"],))
            self._forget_file(db, row["file"])

    def forget_older(self, days: int) -> int:
        """Delete the entries not used for days (the pinned ones stay); how many."""
        if days <= 0 or not self.path.exists():
            return 0
        cutoff = time.time() - days * DAY
        with self._db() as db:
            old = db.execute("SELECT id, file FROM items WHERE pinned=0 AND used < ?",
                             (cutoff,)).fetchall()
            for row in old:
                db.execute("DELETE FROM items WHERE id=?", (row["id"],))
                self._forget_file(db, row["file"])
        return len(old)

    def _forget_file(self, db, name: str | None) -> None:
        if name and not db.execute("SELECT 1 FROM items WHERE file=?", (name,)).fetchone():
            (self.images / name).unlink(missing_ok=True)

    def items(self, search: str = "", limit: int | None = None) -> list[dict]:
        """The entries (pinned first, then the newest), whose text or note has search
        in it (ignoring case and accents). search may start with a filter word ("img",
        "pin", "today": see FILTER_WORDS)."""
        if not self.path.exists():
            return []
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM items ORDER BY pinned DESC, used DESC")]
        only, search = split_filter(search)
        if only == "image":
            rows = [r for r in rows if r["kind"] == "image"]
        elif only == "pinned":
            rows = [r for r in rows if r["pinned"]]
        elif only == "today":  # desde la medianoche de hoy, hora local
            midnight = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
            rows = [r for r in rows if r["used"] >= midnight]
        want = deaccent(search).lower()
        if want:
            rows = [r for r in rows if want in deaccent(
                f"{r['text'] or ''} {r.get('note') or ''}").lower()]
        return rows[:limit] if limit else rows

    def get(self, item_id: int) -> dict | None:
        if not self.path.exists():
            return None
        with self._db() as db:
            row = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        return dict(row) if row else None

    def newest(self) -> dict | None:
        """The entry copied last (by time: the pinned ones don't go first here)."""
        if not self.path.exists():
            return None
        with self._db() as db:
            row = db.execute("SELECT * FROM items ORDER BY used DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def pin(self, item_id: int, pinned: bool) -> None:
        with self._db() as db:
            db.execute("UPDATE items SET pinned=? WHERE id=?", (int(pinned), item_id))

    def set_note(self, item_id: int, note: str) -> None:
        with self._db() as db:
            db.execute("UPDATE items SET note=? WHERE id=?", (note.strip() or None, item_id))

    def set_text(self, item_id: int, text: str) -> int:
        """Change the text of an entry; if another entry has that text already, it goes
        (its note and pin come here). The id of the entry."""
        data = text.encode("utf-8", "surrogatepass")
        digest = self._digest("text", data)
        with self._db() as db:
            other = db.execute("SELECT * FROM items WHERE digest=? AND id<>?",
                               (digest, item_id)).fetchone()
            if other is not None:
                db.execute("DELETE FROM items WHERE id=?", (other["id"],))
                db.execute("UPDATE items SET pinned=MAX(pinned, ?), "
                           "note=COALESCE(note, ?) WHERE id=?",
                           (other["pinned"], other["note"], item_id))
            db.execute("UPDATE items SET text=?, digest=?, size=? WHERE id=? AND kind='text'",
                       (text, digest, len(data), item_id))
        return item_id

    def delete(self, item_id: int) -> None:
        with self._db() as db:
            row = db.execute("SELECT file FROM items WHERE id=?", (item_id,)).fetchone()
            db.execute("DELETE FROM items WHERE id=?", (item_id,))
            if row:
                self._forget_file(db, row["file"])

    def clear(self, keep_pinned: bool = True) -> int:
        """Delete the history (but the pinned entries); how many entries went."""
        if not self.path.exists():
            return 0
        with self._db() as db:
            rows = db.execute("SELECT id, file FROM items" +
                              (" WHERE pinned=0" if keep_pinned else "")).fetchall()
            for row in rows:
                db.execute("DELETE FROM items WHERE id=?", (row["id"],))
                self._forget_file(db, row["file"])
        return len(rows)

    def image_path(self, item: dict) -> Path | None:
        return self.images / item["file"] if item.get("file") else None


NEW_COLUMNS = ("app", "note")
# "clip img", "clip pin", "clip today" (y en español): solo esas entradas
FILTER_WORDS = {"img": "image", "image": "image", "images": "image", "imagen": "image",
                "imagenes": "image", "pin": "pinned", "pinned": "pinned",
                "fijadas": "pinned", "today": "today", "hoy": "today"}


def split_filter(search: str) -> tuple[str, str]:
    """("image", "cat") for "img cat"; ("", search) when it starts with no filter word."""
    first, _, rest = search.strip().partition(" ")
    only = FILTER_WORDS.get(deaccent(first).lower(), "")
    return (only, rest.strip()) if only else ("", search)


def put_text(text: str, target: str) -> None:
    """The text on the clipboard or in the selection (target "primary")."""
    from py_abbr_desktop import set_clipboard, set_primary

    (set_primary if target == "primary" else set_clipboard)(text)


def describe(item: dict) -> str:
    """One line for an entry: its text, or what picture it is."""
    if item["kind"] == "image":
        size = f"{item['width']}×{item['height']} " if item.get("width") else ""
        kind = (item.get("mime") or "image/").split("/")[-1].upper()
        return f"[{size}{kind}, {max(1, round(item['size'] / 1024))} KB]"
    return item["text"]


# ------------------------------------------------------------------ watching


def run_quiet(cmd: list[str], limit: int | None = None, timeout: float = 3) -> bytes | None:
    """The output of cmd (up to limit bytes; None if longer, or if it failed)."""
    try:
        done = subprocess.run(host_cmd(cmd, watch=True), capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    if limit is not None and len(done.stdout) > limit:
        return None
    return done.stdout


def read_wayland(source: str, state: str, max_bytes: int, images: bool,
                 run=run_quiet) -> dict:
    """What a change of the Wayland clipboard (or primary selection) brought, read with
    wl-paste: {"source", "state", "types", "text" or "image" and "mime", "secret"}."""
    flag = ["--primary"] if source == "primary" else []
    event = {"source": source, "state": state, "types": [], "secret": False}
    if state in ("nil", "clear"):
        return event
    types = (run(["wl-paste", *flag, "--list-types"]) or b"").decode(errors="replace").split()
    event["types"] = types
    if not types:
        event["state"] = "nil"
        return event
    if SECRET_TYPE in types or state == "sensitive":
        value = run(["wl-paste", *flag, "--type", SECRET_TYPE]) or b"secret"
        event["secret"] = value.strip() != b"public"
        return event
    has_text = any(t in types for t in TEXT_TYPES)
    image = next((t for t in IMAGE_TYPES if t in types), None)
    if images and image and not has_text:
        data = run(["wl-paste", *flag, "--type", image], limit=max_bytes)
        if data:
            event.update(image=data, mime=image)
        return event
    if has_text:
        kind = next(t for t in TEXT_TYPES if t in types)
        data = run(["wl-paste", *flag, "--no-newline", "--type", kind], limit=max_bytes)
        if data is not None:
            event["text"] = data.decode("utf-8", errors="replace")
    return event


def wayland_can_watch() -> bool:
    """Whether the compositor lets wl-paste watch the clipboard (data control)."""
    if not os.environ.get("WAYLAND_DISPLAY") or not which("wl-paste"):
        return False
    # sin data control, --watch termina enseguida con un mensaje de error
    try:
        probe = subprocess.Popen(host_cmd(["wl-paste", "--watch", "true"]), stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        try:
            probe.wait(0.5)
            return False
        except subprocess.TimeoutExpired:
            probe.terminate()
            return True
    except OSError:
        return False


class Watcher:
    """Looks at the clipboard and keeps what is new in history.

    settings() gives the [clipboard] table in use; active_window(callback), if given,
    finds the focused window (for exclude); set_clipboard(item) puts an entry back. The
    reading is done in threads; what is kept is decided in GLib's main loop.
    """

    def __init__(self, history: History, settings, active_window=None, set_entry=None,
                 backend: str | None = None, set_text=None):
        self.history, self.settings = history, settings
        # set_text(text, "clipboard" | "primary"), for sync_selection
        self.set_text = set_text or put_text
        self.last_synced: str | None = None
        self.sync_timer = None
        self.active_window, self.set_entry = active_window, set_entry
        self.backend = backend  # "wayland", "xcb", or None (find it at start)
        self.processes: list[subprocess.Popen] = []
        self.paused_until = 0.0  # time.time() until which nothing is kept (inf: until resumed)

    def pause(self, minutes: float = 0) -> None:
        """Keep nothing for minutes (0: until resume)."""
        self.paused_until = time.time() + minutes * 60 if minutes > 0 else math.inf

    def resume(self) -> None:
        self.paused_until = 0.0

    def paused(self) -> bool:
        return time.time() < self.paused_until

    def start(self) -> str:
        """Start watching; returns how ("wayland", "xcb" or "" if it can't)."""
        self.stop()  # (the changes come to GLib's main loop, which Qt's runs too)
        self.history.forget_older(self.settings()["max_age_days"])
        if self.backend is None:
            if wayland_can_watch():
                self.backend = "wayland"
            elif os.environ.get("DISPLAY") and XCB_HELPER.exists():
                self.backend = "xcb"
            else:
                self.backend = ""
        settings = self.settings()
        # la selección se mira también para llevarla al portapapeles (sync_selection)
        watch_primary = settings["primary"] or settings["sync_selection"]
        sources = ["clipboard"] + (["primary"] if watch_primary else [])
        if self.backend == "wayland":
            for source in sources:
                flag = ["--primary"] if source == "primary" else []
                # el contenido se descarta: solo avisa, con el estado de wl-paste
                notifier = ["sh", "-c", 'cat >/dev/null; echo "${CLIPBOARD_STATE:-data}"']
                self._spawn(host_cmd(["wl-paste", *flag, "--watch", *notifier], watch=True), source)
        elif self.backend == "xcb":
            env = {**os.environ, "QT_QPA_PLATFORM": "xcb"}
            args = [sys.executable, str(XCB_HELPER), *sources]
            self._spawn(args, "xcb", env=env)
        return self.backend

    def _spawn(self, cmd: list[str], source: str, env=None) -> None:
        try:
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       stdin=subprocess.DEVNULL, env=env)
        except OSError as e:
            print(f"clipboard watcher: {e}", file=sys.stderr)
            return
        self.processes.append(process)
        threading.Thread(target=self._read, args=(process, source), daemon=True).start()

    def _read(self, process: subprocess.Popen, source: str) -> None:
        """Each line of the watcher is a change (in a thread: reading may take a while)."""
        from gi.repository import GLib

        for line in process.stdout:
            line = line.decode(errors="replace").strip()
            if not line:
                continue
            settings = self.settings()
            max_bytes = int(settings["max_size_mb"] * 1_000_000)
            if source == "xcb":
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if "image" in event:
                    import base64

                    event["image"] = base64.b64decode(event["image"])
            else:
                event = read_wayland(source, line, max_bytes, settings["images"])
            GLib.idle_add(self.handle, event)

    def stop(self) -> None:
        for process in self.processes:
            process.terminate()
        self.processes = []

    # ---- deciding (main loop)

    def handle(self, event: dict) -> bool:
        """Keep what event brought, or put the last entry back if it emptied it."""
        if self.paused():  # pausado desde la bandeja: nada se guarda, nada se devuelve
            return False
        settings = self.settings()
        if event.get("state") in ("nil", "clear") or (
                not event.get("types") and "text" not in event and "image" not in event):
            if event.get("source") == "clipboard" and settings["keep_contents"]:
                from gi.repository import GLib

                GLib.timeout_add(RESTORE_DELAY_MS, self.restore_if_empty)
            return False
        if event.get("secret"):
            return False  # a password: never kept
        if settings["sync_selection"]:
            self.sync(event)
        # what is only selected changes at every move of the mouse: KWin is not asked
        # where it comes from, unless some program is excluded
        ask = self.active_window is not None and (
            settings["exclude"] or event.get("source", "clipboard") == "clipboard")
        if not ask:
            self.keep(event)
        else:
            def with_window(apps):
                if not any(app in settings["exclude"] for app in apps):
                    self.keep(event, apps[0] if apps else None)
            self.active_window(with_window)
        return False

    def sync(self, event: dict) -> None:
        """Selection to clipboard, or clipboard to selection, a moment later. The text
        that comes back from the other side is not sent again."""
        text = event.get("text")
        if not text or text == self.last_synced or being_pasted(text):
            return
        self.last_synced = text
        target = "clipboard" if event.get("source") == "primary" else "primary"
        from gi.repository import GLib

        if self.sync_timer is not None:  # la selección aún crecía: solo la última
            GLib.source_remove(self.sync_timer)
        self.sync_timer = GLib.timeout_add(SYNC_DELAY_MS, self._sync_now, text, target)

    def _sync_now(self, text: str, target: str) -> bool:
        self.sync_timer = None
        try:
            self.set_text(text, target)
        except Exception as e:
            print(f"selection not synced: {e}", file=sys.stderr)
        return False

    def keep(self, event: dict, app: str | None = None) -> int | None:
        settings = self.settings()
        if event.get("source") == "primary" and not settings["primary"]:
            return None  # mirada solo para sincronizarla, no para guardarla
        max_bytes = int(settings["max_size_mb"] * 1_000_000)
        source = event.get("source", "clipboard")
        if event.get("image") and settings["images"]:
            return self.history.add_image(event["image"], event.get("mime", "image/png"),
                                          source, settings["max_items"], max_bytes, app)
        if event.get("text") is not None:
            text = event["text"]
            # lo que py-abbr pega y luego quita, y lo que el usuario no quiere guardar
            if being_pasted(text) or ignored(text, settings["ignore"]):
                return None
            kept = self.history.add_text(text, source, settings["max_items"], max_bytes, app)
            self.history.forget_older(settings["max_age_days"])
            return kept
        return None

    def restore_if_empty(self) -> bool:
        """Put the newest entry back, if the clipboard is still empty (Klipper may
        have done it already)."""
        if self.backend == "wayland" and run_quiet(["wl-paste", "--list-types"]):
            return False
        item = self.history.newest()
        if item is not None and self.set_entry is not None:
            self.set_entry(item)
        return False
