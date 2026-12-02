"""Buscar emojis: con unos datos de CLDR de mentira, sin ellos, y desde el motor."""

import os
import tempfile
import unittest
from pathlib import Path

import support
import py_abbr_emoji as emoji

EN = """<ldml><annotations>
<annotation cp="⭐">astronomy | medium | star | stars | white</annotation>
<annotation cp="⭐" type="tts">star</annotation>
<annotation cp="🌟">glow | glowing | night | shining | sparkle | star</annotation>
<annotation cp="🌟" type="tts">glowing star</annotation>
<annotation cp="❤">emotion | heart | love | red</annotation>
<annotation cp="❤" type="tts">red heart</annotation>
<annotation cp="⋆">operator | star</annotation>
<annotation cp="⋆" type="tts">star operator</annotation>
<annotation cp="👍">+1 | hand | thumb | up</annotation>
<annotation cp="👍" type="tts">thumbs up</annotation>
</annotations></ldml>"""
EN_DERIVED = """<ldml><annotations>
<annotation cp="👍🏽">+1 | hand | medium skin tone | thumb | up</annotation>
<annotation cp="👍🏽" type="tts">thumbs up: medium skin tone</annotation>
<annotation cp="🇨🇴" type="tts">flag: Colombia</annotation>
</annotations></ldml>"""
ES = """<ldml><annotations>
<annotation cp="⭐">estelar | estrella</annotation>
<annotation cp="⭐" type="tts">estrella</annotation>
<annotation cp="❤">corazón | emoción | rojo</annotation>
<annotation cp="❤" type="tts">corazón rojo</annotation>
</annotations></ldml>"""


class Emoji(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="py-abbr-cldr-", dir=support.WORK))
        common = root / "unicode" / "cldr" / "common"
        for kind, lang, text in (("annotations", "en", EN), ("annotationsDerived", "en", EN_DERIVED),
                                 ("annotations", "es", ES)):
            (common / kind).mkdir(parents=True, exist_ok=True)
            (common / kind / f"{lang}.xml").write_text(text)
        self.addCleanup(os.environ.__setitem__, "XDG_DATA_DIRS",
                        os.environ.get("XDG_DATA_DIRS", "/usr/share"))
        os.environ["XDG_DATA_DIRS"] = str(root)
        emoji._cache.clear()
        self.addCleanup(emoji._cache.clear)

    def found(self, text, langs=("en",)):
        return [e.emoji for e in emoji.search(text, langs)]

    def test_names_first_and_no_plain_symbols(self):
        self.assertEqual(self.found("star"), ["⭐", "🌟"])  # not ⋆, which is no emoji
        self.assertEqual(self.found("glow"), ["🌟"])
        self.assertEqual(self.found("love"), ["❤"])  # a keyword
        self.assertEqual(self.found("zzz"), [])
        self.assertEqual(emoji.shown("❤"), "❤️")  # drawn as an emoji
        self.assertEqual(emoji.shown("🌟"), "🌟")

    def test_languages(self):
        self.assertEqual(self.found("corazon"), [])  # English only
        langs = emoji.languages_for("en", ["es"])
        self.assertEqual(langs, ("en", "es"))
        self.assertEqual(self.found("corazon", langs), ["❤"])  # without its accent
        entry = emoji.search("estrella", langs)[0]
        self.assertEqual(emoji.label(entry, "en"), ("star", "astronomy, medium, star, stars, white"))
        self.assertEqual(emoji.label(entry, "es")[0], "estrella")

    def test_skin_tones_and_flags(self):
        self.assertEqual(self.found("thumbs up"), ["👍"])
        self.assertEqual(self.found("thumbs up medium"), ["👍🏽"])
        self.assertEqual(self.found("flag colombia"), ["🇨🇴"])

    def test_without_cldr(self):
        os.environ["XDG_DATA_DIRS"] = str(support.WORK / "nothing")
        emoji._cache.clear()
        self.assertIn("🌟", self.found("glowing star"))  # Python's Unicode names

    def test_from_the_engine(self):
        from py_abbr_config import Usage
        from py_abbr_engine import Engine
        desk = support.desktop("")
        engine = Engine(support.config(), Usage(), "test.Abbr", "/test")
        results = engine.match("ex emoji star")
        self.assertEqual([r.title for r in results], ["⭐️  star", "🌟  glowing star"])
        self.assertEqual(results[0].props["category"], "Emoji")
        engine.run(results[1].id)
        self.assertEqual(desk.copied[-1][0], "🌟")
        self.assertIn("Type a word", engine.match("ex emoji")[0].title)
        self.assertEqual(results[1].props["glyph"], "🌟")  # the window draws it as the icon
        engine.cfg.emoji_languages = ["es"]
        self.assertEqual(engine.match("ex emoji corazon")[0].title, "❤️  red heart")


@unittest.skipUnless(support.has_qt(), "no Qt binding")
class InTheWindow(unittest.TestCase):
    def test_each_row_shows_its_emoji(self):
        from py_abbr_qt.QtWidgets import QApplication
        from py_abbr_engine import Result
        import py_abbr_window as W

        self.app = QApplication.instance() or QApplication([])  # kept while it draws

        def picture(text):
            image = W.glyph_icon(text).pixmap(32, 32).toImage()
            return [image.pixelColor(x, y).alpha() for y in range(32) for x in range(32)]

        star, glow, flag = picture("⭐\ufe0f"), picture("🌟"), picture("🇨🇴")
        self.assertNotEqual(star, glow)  # not one icon for all
        # something is drawn, in colour or else in black and white (Qt from pip)
        self.assertTrue(any(star) and any(glow) and any(flag))
        row = Result("\x19🌟", "🌟  glowing star", "x", 0, 1.0, {"glyph": "🌟"})
        self.assertEqual(W.plain_title(row), "glowing star")  # the name only


if __name__ == "__main__":
    unittest.main()
