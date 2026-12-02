# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas del historial del portapapeles propio: guardar, vigilar, listar y usar."""

import shutil
import struct
import tempfile
import unittest
from pathlib import Path

import support
import py_abbr_clipboard as clip
from py_abbr_config import clipboard_settings

QT = support.has_qt()
PNG = (b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", 40, 30) + b"\x08\x06\0\0\0"
       + b"rest of a picture")


class TempHistory(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="py-abbr-clip-"))
        self.addCleanup(shutil.rmtree, self.root)
        self.history = clip.History(self.root / "h.sqlite3", self.root / "images")


class HistoryTest(TempHistory):
    def test_text_kept_exactly_and_newest_first(self):
        self.history.add_text("  one\n")
        self.history.add_text("two")
        self.assertEqual([i["text"] for i in self.history.items()], ["two", "  one\n"])
        self.assertIsNone(self.history.add_text("   "))  # only spaces: not kept

    def test_copied_again_goes_to_the_top(self):
        first = self.history.add_text("a")
        self.history.add_text("b")
        self.assertEqual(self.history.add_text("a"), first)  # the same entry
        self.assertEqual([i["text"] for i in self.history.items()], ["a", "b"])

    def test_limits_keep_the_pinned(self):
        pinned = self.history.add_text("keep me")
        self.history.pin(pinned, True)
        for n in range(15):
            self.history.add_text(f"text {n}", max_items=10)
        items = self.history.items()
        self.assertEqual(len(items), 11)  # ten, and the pinned one
        self.assertEqual(items[0]["text"], "keep me")  # pinned first
        self.assertIsNone(self.history.add_text("x" * 100, max_bytes=50))

    def test_search_delete_clear(self):
        self.history.add_text("Café con leche")
        gone = self.history.add_text("tea")
        self.assertEqual([i["text"] for i in self.history.items("CAFE")], ["Café con leche"])
        self.history.delete(gone)
        self.assertEqual(len(self.history.items()), 1)
        kept = self.history.add_text("pinned")
        self.history.pin(kept, True)
        self.assertEqual(self.history.clear(), 1)
        self.assertEqual([i["text"] for i in self.history.items()], ["pinned"])

    def test_pictures_as_files(self):
        item_id = self.history.add_image(PNG, "image/png")
        item = self.history.get(item_id)
        self.assertEqual((item["kind"], item["width"], item["height"]), ("image", 40, 30))
        self.assertEqual(self.history.image_path(item).read_bytes(), PNG)
        self.assertEqual(clip.describe(item), "[40×30 PNG, 1 KB]")
        self.history.delete(item_id)
        self.assertFalse(self.history.image_path(item).exists())
        self.assertIsNone(self.history.add_image(b"data", "image/x-unknown"))

    def test_a_growing_selection_is_one_entry(self):
        self.history.add_text("Gal", source="primary")
        self.history.add_text("Gallia est", source="primary")
        self.history.add_text("Gallia est omnis", source="primary")
        self.assertEqual([i["text"] for i in self.history.items()], ["Gallia est omnis"])
        self.history.add_text("other", source="primary")
        self.assertEqual(len(self.history.items()), 2)


class HistoryMore(TempHistory):
    def test_old_file_gets_the_new_columns(self):
        import sqlite3
        db = sqlite3.connect(self.root / "h.sqlite3")
        db.execute("""CREATE TABLE items (
            id INTEGER PRIMARY KEY, kind TEXT NOT NULL, text TEXT, file TEXT, mime TEXT,
            digest TEXT UNIQUE NOT NULL, size INTEGER, width INTEGER, height INTEGER,
            source TEXT, created REAL, used REAL, pinned INTEGER DEFAULT 0)""")
        db.commit()
        db.close()
        item = self.history.get(self.history.add_text("x", app="kate"))
        self.assertEqual((item["app"], item["note"]), ("kate", None))

    def test_notes_filters_and_edits(self):
        a = self.history.add_text("first text", app="kate")
        b = self.history.add_text("second text")
        self.history.add_image(PNG, "image/png")
        self.history.set_note(a, "invoice for Ana")
        self.assertEqual([i["id"] for i in self.history.items("invoice")], [a])  # the note
        self.assertEqual([i["kind"] for i in self.history.items("img")], ["image"])
        self.history.pin(b, True)
        self.assertEqual([i["id"] for i in self.history.items("pin")], [b])
        self.assertEqual(len(self.history.items("today")), 3)
        self.assertEqual(len(self.history.items("hoy text")), 2)
        self.assertEqual(clip.split_filter("imágenes gato"), ("image", "gato"))
        self.assertEqual(clip.split_filter("pinza"), ("", "pinza"))
        # the text changed to the one of another entry: they become one
        self.history.set_text(a, "second text")
        items = [i for i in self.history.items() if i["kind"] == "text"]
        self.assertEqual(len(items), 1)
        self.assertEqual((items[0]["id"], items[0]["note"], items[0]["pinned"]),
                         (a, "invoice for Ana", 1))

    @unittest.skipUnless(QT, "no Qt binding")
    def test_entry_changes(self):
        from py_abbr_entry import changes
        item = {"kind": "text", "text": "a", "note": None}
        self.assertEqual(changes(item, "a", ""), {})
        self.assertEqual(changes(item, "b", " tag "), {"text": "b", "note": "tag"})
        self.assertEqual(changes(item, "  ", ""), {})  # not an empty text
        self.assertEqual(changes({"kind": "image", "note": "x"}, "", ""), {"note": ""})


class Settings(unittest.TestCase):
    def test_checked(self):
        s = clipboard_settings({"history": "nonsense", "max_items": 1, "exclude": ["KeePassXC "],
                                "images": "yes"})
        self.assertEqual((s["history"], s["max_items"], s["exclude"], s["images"]),
                         ("own", 10, ["keepassxc"], True))

    def test_patterns_keep_their_case_and_bad_ones_go(self):
        s = clipboard_settings({"ignore": [r"^\d{6}$", "(unclosed", "PIN \\w+", " "],
                                "max_age_days": -3})
        self.assertEqual(s["ignore"], [r"^\d{6}$", "PIN \\w+"])
        self.assertEqual(s["max_age_days"], 0)


class ReadWayland(unittest.TestCase):
    def fake(self, outputs):
        calls = []

        def run(cmd, limit=None, timeout=3):
            calls.append(cmd)
            for key, value in outputs.items():
                if key in cmd:
                    return value
            return outputs.get("--list-types")
        return run, calls

    def test_text(self):
        run, calls = self.fake({"--list-types": b"text/plain\ntext/plain;charset=utf-8\n",
                                "--no-newline": "hola".encode()})
        event = clip.read_wayland("clipboard", "data", 1000, True, run=run)
        self.assertEqual(event["text"], "hola")
        self.assertIn("text/plain;charset=utf-8", calls[-1])

    def test_password_is_secret(self):
        run, _ = self.fake({"--list-types": f"text/plain\n{clip.SECRET_TYPE}\n".encode(),
                            clip.SECRET_TYPE: b"secret"})
        event = clip.read_wayland("clipboard", "data", 1000, True, run=run)
        self.assertTrue(event["secret"])
        self.assertNotIn("text", event)

    def test_picture_and_empty(self):
        run, _ = self.fake({"--list-types": b"image/png\n", "image/png": PNG})
        self.assertEqual(clip.read_wayland("primary", "data", 10_000, True, run=run)["image"], PNG)
        self.assertNotIn("image", clip.read_wayland("clipboard", "data", 10_000, False, run=run))
        self.assertEqual(clip.read_wayland("clipboard", "nil", 1, True, run=run)["state"], "nil")


class WatcherTest(TempHistory):
    def watcher(self, **settings):
        values = clipboard_settings(settings)
        self.restored = []
        return clip.Watcher(self.history, lambda: values, set_entry=self.restored.append,
                            backend="wayland")

    def test_keeps_text_not_secrets(self):
        w = self.watcher()
        w.handle({"source": "clipboard", "state": "data", "types": ["text/plain"], "text": "x"})
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "secret": True})
        self.assertEqual([i["text"] for i in self.history.items()], ["x"])

    def test_where_it_was_copied(self):
        w = self.watcher()
        w.active_window = lambda callback: callback(["kate", "org.kde.kate"])
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "x"})
        self.assertEqual(self.history.items()[0]["app"], "kate")
        asked = []
        w.active_window = lambda callback: asked.append(1)
        w.handle({"source": "primary", "state": "data", "types": ["t"], "text": "sel"})
        self.assertEqual(asked, [])  # not for each selection

    def test_selection_in_step(self):
        from gi.repository import GLib
        sent = []
        w = self.watcher(sync_selection=True)
        w.set_text = lambda text, target: sent.append((text, target))
        for text in ("a", "ab", "abc"):  # a selection that grows: only the last goes
            w.handle({"source": "primary", "state": "data", "types": ["t"], "text": text})
        loop = GLib.MainLoop()
        GLib.timeout_add(clip.SYNC_DELAY_MS + 200, loop.quit)
        loop.run()
        self.assertEqual(sent, [("abc", "clipboard")])
        # it comes back from the clipboard: not sent again
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "abc"})
        self.assertIsNone(w.sync_timer)
        # the selection is not kept unless primary is on
        self.assertEqual([i["text"] for i in self.history.items()], ["abc"])
        self.assertEqual(self.history.items()[0]["source"], "clipboard")

    def test_ignored_texts(self):
        w = self.watcher(ignore=[r"^\d{6}$", "(?i)iban"])
        for text in ("123456", "my IBAN is …", "1234567"):
            w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": text})
        self.assertEqual([i["text"] for i in self.history.items()], ["1234567"])

    def test_what_py_abbr_pastes_is_not_kept(self):
        note = self.root / "pasting.json"
        original = clip.PASTING_FILE
        clip.PASTING_FILE = note
        try:
            clip.mark_pasting("\\emph{}", None)
            w = self.watcher()
            w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "\\emph{}"})
            w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "other"})
            self.assertEqual([i["text"] for i in self.history.items()], ["other"])
            note.write_text('{"until": 0, "digests": []}')  # a note that ended
            self.assertFalse(clip.being_pasted("\\emph{}"))
        finally:
            clip.PASTING_FILE = original

    def test_paused(self):
        w = self.watcher()
        w.pause(5)
        self.assertTrue(w.paused())
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "secret"})
        w.handle({"source": "clipboard", "state": "nil"})  # not even put back
        w.resume()
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "kept"})
        self.assertEqual([i["text"] for i in self.history.items()], ["kept"])
        self.assertEqual(self.restored, [])
        w.pause()  # until resumed
        self.assertEqual(w.paused_until, float("inf"))

    def test_old_entries_forgotten(self):
        import time
        old = self.history.add_text("old")
        pinned = self.history.add_text("old but pinned")
        self.history.pin(pinned, True)
        with self.history._db() as db:  # ten days ago
            db.execute("UPDATE items SET used=?", (time.time() - 10 * clip.DAY,))
        self.history.add_text("new")
        self.assertEqual(self.history.forget_older(0), 0)  # 0: never
        self.assertEqual(self.history.forget_older(30), 0)
        self.assertEqual(self.history.forget_older(7), 1)
        self.assertIsNone(self.history.get(old))
        self.assertEqual(sorted(i["text"] for i in self.history.items()),
                         ["new", "old but pinned"])

    def test_excluded_programs(self):
        w = self.watcher(exclude=["org.keepassxc.keepassxc"])
        w.active_window = lambda callback: callback(["org.keepassxc.keepassxc"])
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "pw"})
        w.active_window = lambda callback: callback(["org.kde.kate"])
        w.handle({"source": "clipboard", "state": "data", "types": ["t"], "text": "ok"})
        self.assertEqual([i["text"] for i in self.history.items()], ["ok"])

    def test_puts_the_last_back_when_empty(self):
        from gi.repository import GLib

        self.history.add_text("last one")
        w = self.watcher()
        original = clip.run_quiet
        clip.run_quiet = lambda cmd, limit=None, timeout=3: None  # still empty
        try:
            w.handle({"source": "clipboard", "state": "nil", "types": []})
            loop = GLib.MainLoop()
            GLib.timeout_add(clip.RESTORE_DELAY_MS + 200, loop.quit)
            loop.run()
        finally:
            clip.run_quiet = original
        self.assertEqual([i["text"] for i in self.restored], ["last one"])

    def test_not_put_back_when_turned_off_or_filled(self):
        self.history.add_text("last one")
        w = self.watcher(keep_contents=False)
        w.handle({"source": "clipboard", "state": "nil", "types": []})
        original = clip.run_quiet
        clip.run_quiet = lambda cmd, limit=None, timeout=3: b"text/plain\n"  # Klipper did it
        try:
            self.assertFalse(self.watcher().restore_if_empty())
        finally:
            clip.run_quiet = original
        self.assertEqual(self.restored, [])


class EngineTest(TempHistory):
    def setUp(self):
        super().setUp()
        self.desk = support.desktop("x")
        from py_abbr_config import Usage
        from py_abbr_engine import Engine
        import py_abbr_engine

        self.images = []
        py_abbr_engine.set_clipboard_image = lambda path, mime: self.images.append((str(path), mime))
        self.engine = Engine(support.config(), Usage(), "a", "/a")
        self.engine.history = self.history

    def test_clip_lists_and_copies_the_own_history(self):
        self.history.add_text("first")
        image = self.history.add_image(PNG, "image/png")
        results = self.engine.match("ex clip")
        self.assertEqual(results[0].icon, "image-x-generic")  # the newest
        self.assertEqual(results[1].title, "first")
        self.engine.run(results[1].id)
        self.assertEqual(self.desk.copied[-1][0], "first")
        self.engine.run(results[0].id)
        self.assertEqual(self.images[-1][1], "image/png")
        self.assertTrue(self.engine.pin(results[1].id))
        self.assertTrue(self.history.items()[0]["pinned"])
        self.assertTrue(self.engine.forget(f"\x1bh{image}"))
        self.assertEqual(len(self.history.items()), 1)

    def test_klipper_when_asked(self):
        self.desk.history = ["from klipper"]
        self.engine.cfg.clipboard = dict(self.engine.cfg.clipboard, history="klipper")
        titles = [r.title for r in self.engine.match("ex clip")]
        self.assertIn("from klipper", titles)


@unittest.skipUnless(QT, "no Qt binding")
class HelperTest(unittest.TestCase):
    def test_events_of_the_x11_helper(self):
        from py_abbr_qt.QtCore import QMimeData
        from py_abbr_qt.QtWidgets import QApplication
        import py_abbr_clipwatch as helper

        QApplication.instance() or QApplication([])
        mime = QMimeData()
        mime.setText("hello")
        event = helper.event_of(mime, "clipboard")
        self.assertEqual((event["state"], event["text"]), ("data", "hello"))
        mime.setData(clip.SECRET_TYPE, b"secret")
        self.assertTrue(helper.event_of(mime, "clipboard")["secret"])
        self.assertEqual(helper.event_of(QMimeData(), "primary")["state"], "nil")


if __name__ == "__main__":
    unittest.main()
