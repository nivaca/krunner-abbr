"""Proponer una abreviatura para los ejemplos: el TOML, el aviso y la dirección."""

import unittest
from urllib.parse import parse_qs, urlparse

import support

try:
    from py_abbr_qt.QtWidgets import QApplication, QDialog

    import py_abbr_settings as settings
    import py_abbr_suggest as sg

    APP = QApplication.instance() or QApplication([])
    QT = True
except ImportError:  # sin Qt: estas pruebas se saltan
    QT = False


@unittest.skipUnless(QT, "no Qt binding")
class Suggest(unittest.TestCase):
    def setUp(self):
        support.desktop("")  # nothing real: neither clipboard nor browser
    def test_personal_hints(self):
        self.assertEqual(sg.personal_hints("isod = \"{date}\""), [])
        hints = sg.personal_hints("Ana <ana@example.org>, +57 300 123 4567")
        self.assertEqual(len(hints), 2)
        self.assertIn("ana@example.org", hints[0])

    def test_the_address_of_the_issue(self):
        url, fits = sg.issue_url("isod", '[abbr]\nisod = "{date}"')
        self.assertTrue(fits)
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query["title"], ["Example: isod"])
        self.assertIn('```toml\n[abbr]\nisod = "{date}"\n```', query["body"][0])
        url, fits = sg.issue_url("long", "x" * 9000)  # too long: pasted by hand
        self.assertFalse(fits)
        self.assertLess(len(url), sg.MAX_URL)

    def test_from_the_settings_dialog(self):
        opened, copied = [], []
        exec_ = sg.SuggestDialog.exec
        sg.SuggestDialog.exec = lambda self: QDialog.DialogCode.Accepted
        original = sg.suggest
        sg.suggest = lambda key, toml, parent=None: original(
            key, toml, parent, open_url=opened.append, set_clipboard=copied.append)
        try:
            dialog = settings.SettingsDialog()
            dialog.select_key("sig")
            dialog.menu_exec = lambda menu, where: menu.actions()[2]  # the third: suggest
            row = dialog.list.currentRow()
            dialog.entry_menu(dialog.list.visualItemRect(dialog.list.item(row)).center())
        finally:
            sg.SuggestDialog.exec = exec_
            sg.suggest = original
        self.assertEqual(len(opened), 1)
        body = parse_qs(urlparse(opened[0]).query)["body"][0]
        self.assertIn("```toml\n[abbr.sig]\ntext = ", body)  # it has a description: a table
        self.assertEqual(copied, [])

    def test_a_table_and_the_warning(self):
        entry = {"key": "mail", "text": "ana@example.org", "description": "my mail"}
        toml = "\n".join(settings.entry_toml(entry)).strip()
        self.assertTrue(toml.startswith("[abbr.mail]"))
        dialog = sg.SuggestDialog("mail", toml)
        self.assertFalse(dialog.warning.isHidden())
        self.assertIn("ana@example.org", dialog.warning.text())
        dialog.edit.setPlainText("")
        self.assertFalse(dialog.open_btn.isEnabled())


if __name__ == "__main__":
    unittest.main()
