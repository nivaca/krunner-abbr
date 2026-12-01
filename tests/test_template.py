# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de la expansión de plantillas: argumentos, portapapeles, preguntas, cursor."""

import unittest
from datetime import datetime

import support
from krunner_abbr_template import (CURSOR_MARK, ask_prompts, expand, needs_input, split_cursor,
                                   uses_arg)


class Expand(unittest.TestCase):
    def setUp(self):
        self.desk = support.desktop("hello world")
        support.config()  # fills the texts that {abbr:…} includes

    def test_arguments(self):
        self.assertEqual(expand("{arg}", "x y"), "x y")
        self.assertEqual(expand("{arg1}-{arg2}", '"a b" c d'), "a b-c d")
        self.assertTrue(uses_arg("{arg}"))

    def test_input_is_typed_text_or_clipboard(self):
        self.assertEqual(expand("{input|upper}", "typed"), "TYPED")
        self.assertEqual(expand("{input|upper}"), "HELLO WORLD")

    def test_given_clipboard_is_not_read_again(self):
        self.assertEqual(expand("{clipboard} {clipboard}", clipboard="given"), "given given")
        self.assertEqual(self.desk.reads, 0)

    def test_dates_braces_and_includes(self):
        self.assertEqual(expand("{date:%Y}"), str(datetime.now().year))
        self.assertEqual(expand("{{x}}"), "{x}")
        self.assertEqual(expand("{abbr:sig}"), "Best,\nYour Name")

    def test_cursor(self):
        text = expand("\\emph{{{cursor}}}", keep_cursor=True)
        self.assertEqual(text, "\\emph{" + CURSOR_MARK + "}")
        self.assertEqual(split_cursor(text), ("\\emph{}", 1))

    def test_prompts(self):
        template = "{ask:Name=Bob} {ask:Name} {asktext:Msg} {choose:Pick=a, b} {askdate:When}"
        self.assertTrue(needs_input(template))
        self.assertFalse(needs_input("{date}"))
        self.assertEqual([p[:2] for p in ask_prompts(template)],
                         [("ask", "Name"), ("asktext", "Msg"), ("choose", "Pick"),
                          ("askdate", "When")])  # the same label only once
        with self.assertRaises(ValueError):
            expand("{ask:Name}")  # without answers: only when Enter is pressed
        answers = {("ask", "Name"): "Ann", ("asktext", "Msg"): "hi"}
        self.assertEqual(expand("{ask:Name} {asktext:Msg}", answers=answers), "Ann hi")


if __name__ == "__main__":
    unittest.main()
