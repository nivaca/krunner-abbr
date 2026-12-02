"""La Frase rápida de fcitx5: qué abreviaturas van, cómo se escriben y cuándo se avisa."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import support
import py_abbr_quickphrase as qp
from py_abbr_config import Config

TOML = '''
[settings]
quick_phrase = true

[abbr]
sig = { text = "Best regards,\\nAna", aliases = ["firma"] }
eacute = "é"
GPL = "GPL-3.0-or-later"
quote = 'say "hi" \\ bye'
today = "{date}"
web = { text = "https://example.org", action = "open" }
inc = "Re: {abbr:sig}"
both = "{abbr:today}!"
"two words" = "x"
'''


class QuickPhrase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="py-abbr-qp-", dir=support.WORK))
        self.toml = self.dir / "abbreviations.toml"
        self.toml.write_text(TOML)
        self.cfg = Config(self.toml)
        self.cfg.reload_if_changed()
        self.reloads = []
        self.mb = self.dir / "quickphrase.d" / "py-abbr.mb"

    def sync(self):
        return qp.sync(self.cfg, self.mb, reload=lambda: self.reloads.append(1))

    def test_only_fixed_ones(self):
        names = [name for name, _ in qp.phrases(self.cfg)]
        # dates, things to open, and what includes a date are left out
        self.assertEqual(names, ["GPL", "eacute", "firma", "gpl", "inc", "quote", "sig"])
        self.assertIn(("inc", "Re: Best regards,\nAna"), qp.phrases(self.cfg))

    def test_the_format_of_fcitx5(self):
        self.assertEqual(qp.escape("é"), "é")
        self.assertEqual(qp.escape('say "hi" \\ bye'), '"say \\"hi\\" \\\\ bye"')
        self.assertEqual(qp.escape("a\nb"), '"a\\nb"')
        self.assertIn('sig "Best regards,\\nAna"\n', qp.mb_text(self.cfg))

    def test_written_and_removed(self):
        self.assertTrue(self.sync())
        self.assertEqual(self.mb.read_text(), qp.mb_text(self.cfg))
        self.assertFalse(self.sync())  # the same: fcitx5 is not asked again
        self.assertEqual(len(self.reloads), 1)
        self.toml.write_text(TOML.replace("quick_phrase = true", "quick_phrase = false"))
        self.cfg.mtime = None
        self.cfg.reload_if_changed()
        self.assertTrue(self.sync())
        self.assertFalse(self.mb.exists())
        self.assertEqual(len(self.reloads), 2)
        self.assertFalse(self.sync())  # off, and no file: nothing to do

    def test_two_writers_at_once(self):
        import threading
        errors = []
        real_replace = qp.os.replace

        def slow_replace(a, b):  # both have written before either moves its file
            if Path(b) == self.mb:
                barrier.wait(timeout=5)
            real_replace(a, b)

        barrier = threading.Barrier(2)
        qp.os.replace = slow_replace
        try:
            threads = [threading.Thread(target=lambda: errors.append(self.sync()))
                       for _ in range(2)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        finally:
            qp.os.replace = real_replace
        self.assertEqual(self.mb.read_text(), qp.mb_text(self.cfg))
        self.assertEqual(list(self.mb.parent.glob("*.tmp")), [])

    def test_the_add_on_installed_and_removed(self):
        conf, lua = self.dir / "addon" / "pyabbr.conf", self.dir / "lua" / "main.lua"

        def sync():
            return qp.sync(self.cfg, self.mb, reload=lambda: self.reloads.append(1),
                           addon=(conf, lua))

        self.assertTrue(sync())
        self.assertIn("Type=Lua", conf.read_text())
        self.assertIn("addQuickPhraseHandler", lua.read_text())
        self.assertFalse(sync())
        self.cfg.quick_phrase = False
        self.assertTrue(sync())
        self.assertEqual([p.exists() for p in (self.mb, conf, lua)], [False] * 3)

    def test_never_the_real_fcitx5(self):
        self.assertFalse(qp.reload_fcitx())
        self.assertFalse(qp.addon_loaded())
        for path in (qp.QP_FILE, qp.ADDON_CONF, qp.ADDON_LUA):
            self.assertTrue(str(path).startswith(str(support.WORK)))


class LiveEntries(unittest.TestCase):
    """What the running app answers to the add-on."""

    def setUp(self):
        from py_abbr_config import Usage
        from py_abbr_engine import Engine

        support.desktop("clipped")
        self.engine = Engine(support.config(), Usage(), "test.Abbr", "/test")
        self.live = qp.Live(self.engine)

    def test_dates_typed_commands_run(self):
        import datetime

        entries = self.live.phrases("isod")
        self.assertEqual(entries[0][0], datetime.date.today().isoformat())
        self.assertIn("(isod)", entries[0][1])
        # one computed only on Enter: a mark, and running it pastes
        lazy = next(a["key"] for a in self.engine.cfg.abbrs.values() if a.get("lazy"))
        entry = next(e for e in self.live.phrases(lazy) if e[0].startswith(qp.MARK))
        token = entry[0].strip(qp.MARK).split(":")[1]
        ran = []
        self.engine.run = ran.append
        self.assertTrue(self.live.run(token))
        self.assertTrue(ran[0].startswith("\x1a"))  # PASTE_ID: it is pasted
        self.assertFalse(self.live.run("99"))

    def test_fixed_ones_are_in_the_file(self):
        fixed = next(a["key"] for a in self.engine.cfg.abbrs.values() if qp.is_fixed(a))
        self.assertNotIn(f"({fixed})", " ".join(d for _, d in self.live.phrases(fixed)))
        self.assertEqual(self.live.phrases(""), [])
        self.assertIn("\x1f", self.live.answer("isod"))

    def test_no_nul_byte_to_fcitx5(self):
        answer = self.live.answer("|unbase64:AGE=")  # "\x00a"
        self.assertNotIn("\x00", answer)
        self.assertIn("\u2400a", answer)

    def test_the_colon_gives_the_argument(self):
        key = next(a["key"] for a in self.engine.cfg.abbrs.values()
                   if "{arg}" in a["text"] and not qp.is_fixed(a) and not a.get("lazy"))
        commits = [c for c, _ in self.live.phrases(f"{key}:zzword")]
        self.assertTrue(any("zzword" in c for c in commits), commits)


@unittest.skipUnless(shutil.which("lua"), "no lua")
class LuaAddOn(unittest.TestCase):
    """The add-on itself, with a stand-in fcitx module, and busctl replaced."""

    def run_lua(self, body: str, answer: str = "") -> list[str]:
        reply = json.dumps({"type": "s", "data": [answer]})
        harness = "\n".join([
            'package.preload["fcitx"] = function() return {',
            '  QuickPhraseAction = {Commit = 0},',
            '  addQuickPhraseHandler = function() end, addConverter = function() end} end',
            "ran = {}",
            "io.popen = function(cmd) ran[#ran + 1] = cmd",
            f"  return {{read = function() return {json.dumps(reply)} end,",
            "          close = function() end} end",
            "os.execute = function(cmd) ran[#ran + 1] = cmd end",
            f"dofile({json.dumps(str(qp.LUA_SOURCE))})",
            body,
        ])
        out = subprocess.run(["lua", "-"], input=harness, capture_output=True, text=True)
        self.assertEqual(out.stderr, "")
        return out.stdout.splitlines()

    def test_entries_from_the_answer(self):
        mark = qp.MARK
        answer = "\x1e".join(["2026-12-02\x1f2026-12-02  (isod)",
                              f"{mark}py-abbr:1{mark}\x1fAsk (q) ▸",
                              'quote "é" 😀\\ x\x1fx'])
        lines = self.run_lua(
            'for _, e in ipairs(pyabbr_phrases("is\'od")) do print(e[1] .. "|" .. e[2]) end\n'
            "print(ran[1])", answer)
        self.assertEqual(lines[0], "2026-12-02|2026-12-02  (isod)")
        self.assertEqual(lines[1], f"{mark}py-abbr:1{mark}|Ask (q) ▸")
        self.assertEqual(lines[2], 'quote "é" 😀\\ x|x')
        self.assertIn("QuickPhrase s 'is'\\''od'", lines[3])  # quoted for the shell

    def test_nothing_when_py_abbr_is_not_running(self):
        self.assertEqual(self.run_lua('print(pyabbr_phrases("isod"))', ""), ["nil"])

    def test_the_mark_runs_and_writes_nothing(self):
        mark = qp.MARK
        lines = self.run_lua(
            f'print("[" .. pyabbr_convert("{mark}py-abbr:3{mark}") .. "]")\n'
            'print(ran[1])\n'
            'print("[" .. pyabbr_convert("hola") .. "]")')
        self.assertEqual(lines[0], "[]")
        self.assertIn("QuickPhraseRun s 3", lines[1])
        self.assertTrue(lines[1].endswith("&"))
        self.assertEqual(lines[2], "[hola]")


if __name__ == "__main__":
    unittest.main()
