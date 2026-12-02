"""tools/examples.py: leer las propuestas de GitHub y añadirlas a los ejemplos, sin red."""

import importlib.util
import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace

import support

spec = importlib.util.spec_from_file_location("examples", support.ROOT / "tools" / "examples.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)

TABLE = """An abbreviation for the bundled examples (`abbreviations.toml`):

```toml
[abbr.citewd]
text = "{cmd:date} “{clipboard}”"
description = "Quote with the date"
aliases = ["q2"]
```

Why it is useful:
"""
LINE = "```toml\n[abbr]\nshrug = \"¯\\\\_(ツ)_/¯\"\n```"


class Examples(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp(prefix="py-abbr-ex-", dir=support.WORK))
        self.file = folder / "abbreviations.toml"
        shutil.copy(support.ROOT / "abbreviations.toml", self.file)
        self.addCleanup(setattr, ex, "EXAMPLES", ex.EXAMPLES)
        ex.EXAMPLES = self.file
        bodies = {1: TABLE, 2: LINE, 3: "no block", 4: "```toml\n[settings]\nx = 1\n```",
                  5: "```toml\n[abbr]\nisod = \"other\"\n```"}
        self.addCleanup(setattr, ex, "issue", ex.issue)
        ex.issue = lambda n: {"number": n, "body": bodies[n], "author": {"login": "ana"},
                              "title": "Example", "url": "u"}

    def test_parsed_and_checked(self):
        abbrs, error = ex.parse(TABLE)
        self.assertEqual(error, "")
        self.assertEqual(abbrs["citewd"]["aliases"], ["q2"])
        self.assertEqual(ex.parse(LINE)[0], {"shrug": "¯\\_(ツ)_/¯"})
        self.assertIn("no ```toml", ex.parse("nothing")[1])
        self.assertIn("other tables", ex.parse("```toml\n[abbr]\na = 'b'\n[ai]\nx = 1\n```")[1])
        warns = ex.warnings("citewd", abbrs["citewd"], {"isod": "x"})
        self.assertTrue(any("command" in w for w in warns), warns)
        self.assertIn("the name is already in the examples", ex.warnings("ISOD", "x", {"isod": 1}))

    def test_added_at_the_end(self):
        ex.cmd_add(SimpleNamespace(numbers=[1, 2], replace=False))
        data = tomllib.loads(self.file.read_text())["abbr"]
        self.assertEqual(data["citewd"]["text"], "{cmd:date} “{clipboard}”")
        self.assertEqual(data["shrug"], {"text": "¯\\_(ツ)_/¯"})
        self.assertIn("# from #1, by ana", self.file.read_text())
        self.assertEqual(self.file.read_text().count(ex.SECTION), 1)

    def test_refused(self):
        before = self.file.read_text()
        for n in (3, 4, 5):
            with self.assertRaises(SystemExit):
                ex.cmd_add(SimpleNamespace(numbers=[n], replace=False))
        self.assertEqual(self.file.read_text(), before)  # nothing written

    def test_replace(self):
        ex.cmd_add(SimpleNamespace(numbers=[5], replace=True))
        data = tomllib.loads(self.file.read_text())["abbr"]
        self.assertEqual(data["isod"], {"text": "other"})


if __name__ == "__main__":
    unittest.main()
