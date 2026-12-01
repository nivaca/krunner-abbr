# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas del paso de las carpetas de krunner-abbr (hasta la 3.0.0) a las de py-abbr."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support
import py_abbr_config as config

support.desktop("")  # nada toca el escritorio de verdad


class Migrate(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="py-abbr-migrate-"))
        self.new_config = self.root / "config" / "py-abbr"
        self.new_state = self.root / "state" / "py-abbr"
        self.new_config.parent.mkdir()
        self.new_state.parent.mkdir()
        patches = (mock.patch.object(config, "CONFIG_DIR", self.new_config),
                   mock.patch.object(config, "STATE_DIR", self.new_state))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.root)

    def test_moves_once_and_leaves_a_link(self):
        old = self.new_config.with_name("krunner-abbr")
        old.mkdir()
        (old / "abbreviations.toml").write_text("[abbr]\nx = 'y'\n")
        old_state = self.new_state.with_name("krunner-abbr")
        old_state.mkdir()
        (old_state / "usage.json").write_text("{}")
        self.assertEqual(len(config.migrate_old_folders()), 2)
        self.assertEqual((self.new_config / "abbreviations.toml").read_text(), "[abbr]\nx = 'y'\n")
        self.assertTrue((self.new_state / "usage.json").exists())
        self.assertTrue(old.is_symlink())  # krunner-abbr 3 still finds its file
        self.assertTrue((old / "abbreviations.toml").exists())
        self.assertEqual(config.migrate_old_folders(), [])  # only once

    def test_never_over_a_new_folder(self):
        old = self.new_config.with_name("krunner-abbr")
        old.mkdir()
        (old / "abbreviations.toml").write_text("old")
        self.new_config.mkdir()
        (self.new_config / "abbreviations.toml").write_text("new")
        self.assertEqual(config.migrate_old_folders(), [])
        self.assertEqual((self.new_config / "abbreviations.toml").read_text(), "new")
        self.assertFalse(old.is_symlink())

    def test_a_link_moves_as_a_link(self):
        target = self.root / "Dropbox-config"
        target.mkdir()
        (target / "abbreviations.toml").write_text("synced")
        old = self.new_config.with_name("krunner-abbr")
        old.symlink_to(target)
        config.migrate_old_folders()
        self.assertTrue(self.new_config.is_symlink())
        self.assertEqual(self.new_config.resolve(), target.resolve())
        self.assertEqual((old / "abbreviations.toml").read_text(), "synced")

    def test_an_empty_new_folder_does_not_block(self):
        old = self.new_config.with_name("krunner-abbr")
        old.mkdir()
        (old / "abbreviations.toml").write_text("mine")
        self.new_config.mkdir()  # made empty by someone before the move
        config.migrate_old_folders()
        self.assertEqual((self.new_config / "abbreviations.toml").read_text(), "mine")

    def test_nothing_to_move(self):
        self.assertEqual(config.migrate_old_folders(), [])
        self.assertFalse(self.new_config.exists())


if __name__ == "__main__":
    unittest.main()
