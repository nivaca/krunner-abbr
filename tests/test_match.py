# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de cómo una consulta encuentra abreviaturas, órdenes y filtros."""

import unittest

import support
from py_abbr_match import (HIGH, HIGHEST, LOW, LOWEST, builtin_matches, case_style,
                                chain_query, complete_chain, find_matches, keyword_alone,
                                one_edit_apart, split_paste, strip_trigger, typed_key)


class Matching(unittest.TestCase):
    def setUp(self):
        self.desk = support.desktop("")
        self.cfg = support.config()

    def found(self, query: str) -> list[tuple[str, str, int]]:
        return [(a["key"], arg, cat) for a, arg, cat in find_matches(self.cfg, query)]

    def test_exact_prefix_alias_and_words(self):
        self.assertEqual(self.found("ex sig")[0], ("sig", "", HIGHEST))
        self.assertIn(("signoff", "", LOW), self.found("ex si"))
        self.assertEqual(self.found("ex today")[0], ("isod", "", HIGHEST))  # an alias
        self.assertEqual(self.found("ex gh nivaca"), [("gh", "nivaca", HIGHEST)])
        self.assertIn(("mdsig", "", LOWEST), self.found("ex sig"))  # in its description

    def test_words_in_the_text_and_several_words(self):
        from py_abbr_match import has_words, match_reason, plain_text

        keys = [k for k, _, _ in self.found("ex regards")]  # only in the text of signoff
        self.assertIn("signoff", keys)
        self.assertEqual(match_reason(self.cfg, self.cfg.abbrs["signoff"], "ex regards"),
                         "in the text")
        # several words: all of them, in any order, in the name, description or text
        self.assertEqual(self.found("ex date iso")[:2], [("isod", "", LOWEST),
                                                          ("isodt", "", LOWEST)])
        self.assertEqual(self.found("ex iso date")[:2], self.found("ex date iso")[:2])
        self.assertEqual(self.found("ex date zzqq"), [])
        # the description comes before the text
        keys = [k for k, _, _ in self.found("ex signature")]
        self.assertLess(keys.index("mdsig"), len(keys))
        self.assertTrue(has_words("Día de hoy", ["dia", "hoy"]))  # no accents, no case
        self.assertFalse(has_words("today", ["day"]))  # the start of a word only
        self.assertEqual(plain_text({"text": "Hi {clipboard}!"}).split(), ["Hi", "!"])
        self.assertEqual(self.found("ex gh nivaca")[0], ("gh", "nivaca", HIGHEST))

    def test_typos_while_typing_and_closeness(self):
        from py_abbr_match import closeness, match_reason, prefix_typos

        self.assertEqual(prefix_typos("signf", "signoff", 1), 1)
        self.assertEqual(prefix_typos("sgino", "signoff", 1), 1)  # a swap is one typo
        self.assertEqual(prefix_typos("sign", "signoff", 1), 0)
        self.assertIsNone(prefix_typos("sxgnf", "signoff", 1))  # two: too many
        self.assertIn("signoff", [k for k, _, _ in self.found("ex signf")])
        self.assertEqual(match_reason(self.cfg, self.cfg.abbrs["signoff"], "ex signf"),
                         "similar to “signf”")
        self.assertNotIn("signoff", [k for k, _, _ in self.found("ex sgi")])  # under 4
        isod, isodt = self.cfg.abbrs["isod"], self.cfg.abbrs["isodt"]
        self.assertGreater(closeness("iso", isod), closeness("iso", isodt))
        self.assertEqual(closeness("zz", isod), 0.0)

    def test_fallbacks(self):
        from py_abbr_match import fallback_matches

        found = fallback_matches(self.cfg, "ex lucidus sidera")
        self.assertEqual([(a["key"], arg) for a, arg, _ in found], [("web", "lucidus sidera")])
        self.assertEqual(fallback_matches(self.cfg, "ex "), [])
        self.cfg.abbrs["web"] = {**self.cfg.abbrs["web"], "text": "no text taken"}
        self.assertEqual(fallback_matches(self.cfg, "ex x"), [])  # it must take a text

    def test_keyword(self):
        self.assertEqual(self.found("sig"), [])  # without the keyword, nothing
        self.assertEqual(strip_trigger("ex sig", "ex"), "sig")
        self.assertIsNone(strip_trigger("exsig", "ex"))
        self.assertEqual(strip_trigger(";sig", ";"), "sig")  # a symbol needs no space
        self.assertTrue(keyword_alone(self.cfg, "ex "))
        everything = self.found("ex")
        self.assertEqual(len(everything), len(self.cfg.abbrs))
        self.assertTrue(all(cat in (HIGH, LOW) for _, _, cat in everything))

    def test_clipboard_given_for_when(self):
        find_matches(self.cfg, "ex", clipboard="https://example.org")
        self.assertEqual(self.desk.reads, 0)

    def test_typos(self):
        self.assertTrue(one_edit_apart("sig", "sgi"))
        self.assertTrue(one_edit_apart("sig", "sign"))
        self.assertFalse(one_edit_apart("sig", "abc"))

    def test_fuzzy(self):
        from py_abbr_match import fuzzy_gap, match_reason

        self.assertEqual(fuzzy_gap("isd", "isod"), 1)
        self.assertEqual(fuzzy_gap("lpsm", "lipsum"), 2)
        self.assertIsNone(fuzzy_gap("sdi", "isod"))  # the first letter must agree
        self.assertIsNone(fuzzy_gap("idos", "isod"))  # in order
        keys = [k for k, _, _ in self.found("ex mcrns")]  # not a typo: two letters missing
        self.assertIn("macrons", keys)
        abbr = self.cfg.abbrs["macrons"]
        self.assertEqual(match_reason(self.cfg, abbr, "ex mcrns"), "the letters of “mcrns”")
        self.cfg.fuzzy = False
        self.assertNotIn("macrons", [k for k, _, _ in self.found("ex mcrns")])

    def test_only_in_some_programs(self):
        from py_abbr_match import fits_program

        abbr = {"key": "x", "text": "x", "apps": ["kate", "org.kde.kile"]}
        self.assertTrue(fits_program(abbr, ["kate", "org.kde.kate"]))
        self.assertFalse(fits_program(abbr, ["firefox"]))
        self.assertIsNone(fits_program(abbr, None))  # not known: offered
        self.assertIsNone(fits_program({"key": "y", "text": "y"}, ["firefox"]))
        self.cfg.abbrs["isod"]["apps"] = ["kate"]
        def found(query, apps):
            return [a["key"] for a, _, _ in find_matches(self.cfg, query, "", apps)]
        self.assertIn("isod", found("ex isod", ["kate"]))
        self.assertNotIn("isod", found("ex isod", ["firefox"]))
        self.assertIn("isod", found("ex isod", None))
        # alone: first in its program
        listing = {a["key"]: c for a, _, c in find_matches(self.cfg, "ex", "", ["kate"])}
        self.assertGreater(listing["isod"], listing["sig"])

    def test_paste_and_chains(self):
        self.assertEqual(split_paste(self.cfg, "ex sig|paste"), ("ex sig", True))
        self.assertEqual(split_paste(self.cfg, "ex |paste"), ("ex |paste", False))
        self.assertEqual(chain_query(self.cfg, 'ex |replace(a, "b c") hello there'),
                         ('|replace(a, "b c")', "hello there"))
        self.assertEqual(complete_chain("|upp"), ["|upper"])

    def test_builtins_and_case(self):
        self.assertEqual(builtin_matches(self.cfg, "ex settings"), [("settings", HIGHEST)])
        self.assertEqual(builtin_matches(self.cfg, "ex ?"), [("help", HIGHEST)])
        self.assertEqual(typed_key(self.cfg, "ex Sig x"), "Sig")
        self.assertEqual([case_style(t) for t in ("SIG", "Sig", "sig")], ["upper", "title", ""])


class Characters(unittest.TestCase):
    def test_search(self):
        from py_abbr_chars import by_code, search
        self.assertEqual(search("alpha")[0], "α")  # whole word, shortest name first
        self.assertEqual(search("greek capital letter omega")[0], "Ω")  # the exact name
        self.assertEqual(search("em-dash")[0], "—")
        self.assertEqual(len(search("letter")), 30)
        self.assertEqual(search("  "), [])
        self.assertEqual([by_code(t) for t in ("U+00E9", "0xe9", "\\u00e9")], ["é"] * 3)
        self.assertIsNone(by_code("12"))  # bare digits are a name search
        self.assertIsNone(by_code("U+0007"))  # a control character
        self.assertEqual(search("αβ"), ["α", "β"])


if __name__ == "__main__":
    unittest.main()
