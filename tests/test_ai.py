"""Preguntarle a Claude: el campo ai, el filtro ai(), las dos maneras de llamarlo, y que
nada salga del equipo mientras se escribe."""

import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import support
import py_abbr_ai as ai
from py_abbr_config import Config, Usage
from py_abbr_template import is_lazy

TOML = '''
[ai]
backend = "claude-code"
model = "sonnet"
timeout = 9999

[abbr]
plain = "hola"

[abbr.rtben]
ai = "Reformulate this better in English."
description = "Better English"

[abbr.selfix]
ai = "Fix the spelling."
text = "{clipboard|upper}"

[abbr.chain]
text = "{input|ai(Translate into Spanish)}"
'''


def settings(**values):
    return {**ai.AI_DEFAULTS, **values}


class Settings(unittest.TestCase):
    def test_checked(self):
        out = ai.ai_settings({"backend": "API", "timeout": 1, "effort": "huge", "command": " "})
        self.assertEqual(out["backend"], "api")
        self.assertEqual(out["timeout"], ai.TIMEOUT_RANGE[0])
        self.assertEqual(out["effort"], "")
        self.assertEqual(out["command"], "claude")
        self.assertEqual(ai.ai_settings({"backend": "other"})["backend"], "claude-code")
        self.assertEqual(ai.ai_settings("nonsense"), ai.AI_DEFAULTS)

    def test_the_text_between_tags(self):
        self.assertEqual(ai.message(" Fix it. ", "abc"), "Fix it.\n\n<text>\nabc\n</text>")


class ClaudeCode(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.answer = SimpleNamespace(returncode=0, stdout="Better text.\n", stderr="")
        shutil.which, self.which = (lambda c: "/usr/bin/" + c), shutil.which
        self.addCleanup(setattr, shutil, "which", self.which)

    def fake_run(self, args, **kw):
        self.calls.append((args, kw))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def test_the_command_and_its_answer(self):
        out = ai.ask_claude_code("Fix it.", "bad text", settings(model="sonnet"), self.fake_run)
        self.assertEqual(out, "Better text.")
        args, kw = self.calls[0]
        self.assertEqual(args[:2], ["claude", "-p"])
        # no tools, no session kept, no settings, its own system prompt, the model
        self.assertIn("--no-session-persistence", args)
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertEqual(args[args.index("--setting-sources") + 1], "")
        self.assertEqual(args[args.index("--system-prompt") + 1], ai.SYSTEM)
        self.assertEqual(args[args.index("--model") + 1], "sonnet")
        self.assertEqual(kw["input"], ai.message("Fix it.", "bad text"))
        self.assertEqual(kw["cwd"], Path.home())
        self.assertEqual(kw["timeout"], 60.0)

    def test_errors_said_plainly(self):
        self.answer = SimpleNamespace(returncode=1, stdout="", stderr="x\nNot logged in\n")
        with self.assertRaisesRegex(ai.AIError, "Not logged in"):
            ai.ask_claude_code("p", "t", settings(), self.fake_run)
        self.answer = subprocess.TimeoutExpired("claude", 60)
        with self.assertRaisesRegex(ai.AIError, "No answer in 60 s"):
            ai.ask_claude_code("p", "t", settings(), self.fake_run)
        shutil.which = lambda c: None
        with self.assertRaisesRegex(ai.AIError, "not found"):
            ai.ask_claude_code("p", "t", settings(), self.fake_run)


class FakeClient:
    """Stands for anthropic.Anthropic(): what was asked, and an answer."""

    def __init__(self, stop="end_turn", texts=("Hello.",)):
        self.asked = []
        content = [SimpleNamespace(type="thinking", thinking="")] + \
            [SimpleNamespace(type="text", text=t) for t in texts]
        response = SimpleNamespace(stop_reason=stop, content=content,
                                   stop_details=SimpleNamespace(explanation="cyber"))
        create = lambda **kw: self.asked.append(kw) or response
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=create))


@unittest.skipUnless(support.has_module("anthropic"), "no anthropic library")
class Api(unittest.TestCase):
    def test_the_request(self):
        client = FakeClient(texts=("Hel", "lo."))
        out = ai.ask_api("Fix it.", "helo", settings(backend="api", effort="low"), client)
        self.assertEqual(out, "Hello.")
        kw = client.asked[0]
        self.assertEqual(kw["model"], ai.API_MODEL)
        self.assertEqual(kw["system"], ai.SYSTEM)
        self.assertEqual(kw["messages"][0]["content"], ai.message("Fix it.", "helo"))
        self.assertEqual(kw["output_config"], {"effort": "low"})
        self.assertEqual(kw["extra_body"], {"fallbacks": "default"})
        client = FakeClient()
        ai.ask_api("p", "t", settings(backend="api", model="claude-sonnet-5-5"), client)
        self.assertEqual(client.asked[0]["model"], "claude-sonnet-5-5")
        self.assertNotIn("output_config", client.asked[0])

    def test_a_refusal(self):
        with self.assertRaisesRegex(ai.AIError, "declined: cyber"):
            ai.ask_api("p", "t", settings(backend="api"), FakeClient(stop="refusal"))


class Never(unittest.TestCase):
    """Nothing goes out in the tests, nor without text."""

    def test_off_in_tests_and_without_text(self):
        with self.assertRaisesRegex(ai.AIError, "PY_ABBR_NO_AI"):
            ai.ask("p", "text")
        with support.env(PY_ABBR_NO_AI=""):
            with self.assertRaisesRegex(ai.AIError, "no text"):
                ai.ask("p", "  ")


class Abbreviations(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp(prefix="py-abbr-ai-", dir=support.WORK))
        path = folder / "abbreviations.toml"
        path.write_text(TOML)
        self.cfg = Config(path)
        self.cfg.reload_if_changed()
        self.addCleanup(ai.SETTINGS.update, ai.AI_DEFAULTS)
        self.desk = support.desktop("the clipboard")
        self.sent = []
        import py_abbr_engine
        self.addCleanup(setattr, py_abbr_engine, "ask", py_abbr_engine.ask)
        py_abbr_engine.ask = lambda prompt, text: self.sent.append((prompt, text)) or "ANSWER"
        self.addCleanup(setattr, ai, "ask", ai.ask)
        ai.ask = lambda prompt, text, s=None: self.sent.append((prompt, text)) or "ANSWER"

    def engine(self):
        from py_abbr_engine import Engine
        return Engine(self.cfg, Usage(), "test.Abbr", "/test")

    def test_read_from_the_file(self):
        self.assertEqual(self.cfg.ai["model"], "sonnet")
        self.assertEqual(self.cfg.ai["timeout"], ai.TIMEOUT_RANGE[1])
        self.assertEqual(ai.SETTINGS["model"], "sonnet")  # the filter reads them there
        rtben = self.cfg.abbrs["rtben"]
        self.assertEqual(rtben["text"], "{input}")  # what is sent: written text or clipboard
        for key in ("rtben", "selfix", "chain"):
            self.assertTrue(is_lazy(self.cfg.abbrs[key]), key)
        self.assertFalse(is_lazy(self.cfg.abbrs["plain"]))

    def wait(self, engine):
        from gi.repository import GLib
        end = time.monotonic() + 5
        while engine.busy and time.monotonic() < end:
            GLib.MainContext.default().iteration(False)
            time.sleep(0.01)

    def test_nothing_while_typing(self):
        engine = self.engine()
        seen = []
        for query in ("rtben", "rtben some text", "chain", "selfix", "rt", ""):
            seen += engine.match(f"ex {query}".strip())
        self.assertEqual(self.sent, [])
        self.assertIn("Better English", " ".join(r.title for r in seen))
        results = engine.match("ex |ai(Fix it) hello")
        self.assertEqual(self.sent, [])
        self.assertTrue(any("ask Claude" in str(r) for r in results), results)

    def test_on_enter(self):
        engine = self.engine()
        engine.run("rtben\x1fmy own text\x1f")
        self.wait(engine)
        engine.run("rtben\x1f\x1f")
        self.wait(engine)
        engine.run("selfix\x1f\x1f")
        self.wait(engine)
        prompt = "Reformulate this better in English."
        self.assertEqual(self.sent, [(prompt, "my own text"), (prompt, "the clipboard"),
                                     ("Fix the spelling.", "THE CLIPBOARD")])
        self.assertEqual([c[0] for c in self.desk.copied], ["ANSWER"] * 3)
        self.assertTrue(any("Asking Claude" in str(n) for n in self.desk.notes))

    def test_the_filter_on_enter(self):
        engine = self.engine()
        engine.run("chain\x1fhola\x1f")
        self.wait(engine)
        self.assertEqual(self.sent, [("Translate into Spanish", "hola")])
        self.assertEqual(self.desk.copied[-1][0], "ANSWER")

    def test_an_error_is_notified(self):
        import py_abbr_engine

        def fail(prompt, text):
            raise ai.AIError("Not logged in")
        py_abbr_engine.ask = fail
        engine = self.engine()
        engine.run("rtben\x1f\x1f")
        self.wait(engine)
        self.assertEqual(self.desk.copied, [])
        self.assertTrue(any("Not logged in" in str(n) for n in self.desk.notes))


if __name__ == "__main__":
    unittest.main()
