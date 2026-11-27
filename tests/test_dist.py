# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Pruebas de la copia a dist/ del .tar.gz y del .zip (build_rpm.keep_in_dist)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import build_rpm  # noqa: E402


class KeepInDist(unittest.TestCase):
    def test_newest_replaces_older(self):
        """dist/ keeps the newest tarball and zip; the RPM and other kinds stay."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dist = root / "dist"
            dist.mkdir()
            for name in ("krunner-abbr-1.0.tar.gz", "krunner-abbr-1.0.zip",
                         "krunner-abbr-1.0-1.fc45.noarch.rpm"):
                (dist / name).write_text("old")
            out = root / "build"
            out.mkdir()
            for name in ("krunner-abbr-2.0.tar.gz", "krunner-abbr-2.0.zip"):
                (out / name).write_text("new")
            build_rpm.keep_in_dist(out / "krunner-abbr-2.0.tar.gz", "krunner-abbr-*.tar.gz", root)
            build_rpm.keep_in_dist(out / "krunner-abbr-2.0.zip", "krunner-abbr-*.zip", root)
            self.assertEqual(sorted(p.name for p in dist.iterdir()),
                             ["krunner-abbr-1.0-1.fc45.noarch.rpm", "krunner-abbr-2.0.tar.gz",
                              "krunner-abbr-2.0.zip"])
            self.assertEqual((dist / "krunner-abbr-2.0.zip").read_text(), "new")


if __name__ == "__main__":
    unittest.main()
