"""Los primeros pasos: cuándo salen, qué ofrecen con Plasma y sin él, y qué aplican."""

import unittest

import support

try:
    from py_abbr_qt.QtGui import QKeySequence
    from py_abbr_qt.QtWidgets import QApplication

    import py_abbr_app
    import py_abbr_klipper as k
    import py_abbr_welcome as welcome
    from py_abbr_config import USAGE_FILE

    APP = QApplication.instance() or QApplication([])
    QT = True
except ImportError:  # sin Qt: estas pruebas se saltan
    QT = False


@unittest.skipUnless(QT, "no Qt binding")
class Welcome(unittest.TestCase):
    def setUp(self):
        support.desktop("")
        self.calls = []
        # nada de verdad: ni el arranque con la sesión ni Plasma
        saved = {(py_abbr_app, "set_autostart"): py_abbr_app.set_autostart,
                 (py_abbr_app, "autostart_enabled"): py_abbr_app.autostart_enabled,
                 (k, "session_plasma"): k.session_plasma,
                 (k, "shortcut_of"): k.shortcut_of,
                 (k, "set_shortcut"): k.set_shortcut,
                 (k, "replace_klipper"): k.replace_klipper}
        self.addCleanup(lambda: [setattr(m, n, v) for (m, n), v in saved.items()])
        py_abbr_app.set_autostart = lambda on: self.calls.append(("autostart", on))
        py_abbr_app.autostart_enabled = lambda: False

    def with_plasma(self, key=0, taken=(), klipper=True):
        class Plasma:
            def klipper_running(self):
                return klipper
        k.session_plasma = Plasma
        k.shortcut_of = lambda plasma, clip: key
        k.set_shortcut = lambda plasma, clip, new: self.calls.append(("key", clip, new)) \
            or list(taken)
        k.replace_klipper = lambda plasma, autostart: self.calls.append(("klipper",)) or []

    def test_only_the_first_time(self):
        for path in (welcome.SHOWN, USAGE_FILE):
            path.unlink(missing_ok=True)
        self.assertTrue(welcome.first_start())
        welcome.mark_shown()
        self.assertFalse(welcome.first_start())
        welcome.SHOWN.unlink()
        # someone who used py-abbr before doesn't get it by itself
        USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        USAGE_FILE.write_text("{}")
        try:
            self.assertFalse(welcome.first_start())
        finally:
            USAGE_FILE.unlink()

    def test_without_plasma(self):
        k.session_plasma = lambda: None
        dialog = welcome.WelcomeDialog()
        self.assertFalse(dialog.key_edit.isEnabled())
        self.assertFalse(dialog.offer_klipper)
        self.assertTrue(dialog.autostart_check.isChecked())
        self.assertEqual(dialog.apply(), [])
        self.assertEqual(self.calls, [("autostart", True)])

    def test_with_plasma(self):
        self.with_plasma()
        dialog = welcome.WelcomeDialog()
        self.assertTrue(dialog.key_edit.isEnabled())
        self.assertTrue(dialog.offer_klipper)  # Klipper runs
        self.assertFalse(dialog.klipper_check.isChecked())  # never without asking
        dialog.key_edit.setKeySequence(QKeySequence("Meta+A"))
        dialog.klipper_check.setChecked(True)
        dialog.autostart_check.setChecked(False)
        self.assertEqual(dialog.apply(), [])
        self.assertEqual(self.calls, [("key", False, QKeySequence("Meta+A")[0].toCombined()),
                                      ("klipper",)])

    def test_meta_alt_space_proposed(self):
        self.with_plasma()  # no shortcut yet
        dialog = welcome.WelcomeDialog()
        self.assertEqual(dialog.key(), QKeySequence("Meta+Alt+Space")[0].toCombined())
        dialog.autostart_check.setChecked(False)
        self.assertEqual(dialog.apply(), [])
        self.assertEqual(self.calls, [("key", False, welcome.DEFAULT_KEY)])

    def test_the_shortcut_file(self):
        import configparser
        kksrc = support.ROOT / "packaging" / "py-abbr.kksrc"
        conf = configparser.ConfigParser(interpolation=None)
        conf.optionxform = str
        conf.read(kksrc)
        execs = sorted(conf[s]["Exec"] for s in conf.sections() if "Exec" in conf[s])
        self.assertEqual(execs, ["py-abbr app", "py-abbr app --clip"])
        keys = sorted(conf[s]["_launch"] for s in conf.sections() if "_launch" in conf[s])
        self.assertEqual(keys, ["Meta+Alt+Space", "Meta+V"])
        # its name in the list of System Settings, and where it goes
        self.assertTrue(conf["Settings"]["Name"].startswith("py-abbr"))
        spec = (support.ROOT / "packaging" / "py-abbr.spec.in").read_text()
        self.assertIn("%{_datadir}/kcmkeys/py-abbr.kksrc", spec)
        install = (support.ROOT / "install.sh").read_text()
        self.assertIn('"$DATA/kcmkeys/py-abbr.kksrc"', install)
        self.assertIn('"$DATA/kcmkeys/py-abbr.kksrc"', (support.ROOT / "uninstall.sh").read_text())

    def test_key_kept_and_key_taken(self):
        self.with_plasma(key=k.META_V, klipper=False)
        dialog = welcome.WelcomeDialog()
        self.assertFalse(dialog.offer_klipper)  # Klipper is off already
        self.assertEqual(dialog.key(), k.META_V)
        dialog.autostart_check.setChecked(False)
        self.assertEqual(dialog.apply(), [])  # the same key: nothing set again
        self.assertEqual(self.calls, [])
        self.with_plasma(taken=["org.kde.krunner.desktop/_launch"])
        dialog = welcome.WelcomeDialog()
        dialog.key_edit.setKeySequence(QKeySequence("Ctrl+Space"))
        problems = dialog.apply()
        self.assertEqual(len(problems), 1)
        self.assertIn("krunner", problems[0])

    def test_in_spanish(self):
        import py_abbr_i18n as i18n
        from test_i18n import SAME, shown_texts

        self.with_plasma()
        english = shown_texts(welcome.WelcomeDialog())
        i18n.set_language("es")
        try:
            dialog = welcome.WelcomeDialog()
            spanish = shown_texts(dialog)
            self.assertEqual(dialog.windowTitle(), "Bienvenido a py-abbr")
        finally:
            i18n.set_language("en")
        missing = sorted(t for t in english & spanish if not SAME.match(t)
                         and i18n.ES.get(t, t) == t)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
