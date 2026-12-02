"""La Frase rápida de fcitx5: qué abreviaturas van, cómo se escriben y cuándo se avisa."""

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
            barrier.wait()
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

    def test_never_the_real_fcitx5(self):
        self.assertFalse(qp.reload_fcitx())
        self.assertTrue(str(qp.QP_FILE).startswith(str(support.WORK)))


if __name__ == "__main__":
    unittest.main()
