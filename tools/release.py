#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Hace los paquetes de una versión de py-abbr, firmados, y si se pide los publica.

    python3 tools/release.py [--working-tree] [--publish] [--notes-file FILE]
                             [--no-tests] [--no-uv] [--no-appimage] [--no-flatpak]
                             [--no-copr] [--no-zenodo] [--zenodo-draft] [--dry-run] [--yes]

Sin --publish solo construye y firma, en este orden:

1. comprueba que estén rpmbuild, rpmsign, gpg y la clave de firma (SIGNING_KEY de
   build_rpm.py), flatpak-builder y podman o docker (salvo con --no-flatpak y
   --no-appimage) y, salvo con --working-tree, que el repositorio esté en main y sin nada
   por confirmar (así los paquetes son los de HEAD);
2. corre las pruebas, cada archivo en un proceso propio, a la vez (tools/test.py; salvo
   con --no-tests): con el Python del sistema, otra vez sin Qt (como en Copr), y otra en
   el entorno de uv (uv sync --locked, que también revisa que uv.lock siga a
   pyproject.toml; salvo con --no-uv, porque compilar dbus-python y PyGObject necesita
   los paquetes -devel que dice el README);
3. hace el RPM firmado y comprobado (build_rpm.py), el ZIP y el código fuente (.tar.gz),
   y los reúne en build/release/ con la clave pública;
4. hace allí la AppImage (tools/bundle-appimage.py; salvo con --no-appimage) y el
   Flatpak (tools/bundle-flatpak.py; salvo con --no-flatpak); cada uno corre las pruebas
   con su propio Python, salvo con --no-tests;
5. los firma (tools/sign_release.py: ARCHIVO.asc, SHA256SUMS y SHA256SUMS.asc) y
   comprueba cada firma solo con la clave pública que se publica;
6. deja en dist/ el RPM, el ZIP y el .tar.gz, cada uno en lugar de los anteriores (la
   AppImage y el Flatpak no: GitHub los tiene).

Con --publish, después (nunca con --working-tree):

7. manda el RPM de código a Copr (proyecto nivaca/py-abbr), que lo compila para cada
   Fedora del proyecto, y espera el resultado; salvo con --no-copr. Copr va primero: si
   su compilación falla, nada llega a GitHub ni a Zenodo;
8. pone en HEAD la etiqueta vVERSIÓN firmada (git tag --sign) y la comprueba (git tag
   --verify); si la etiqueta ya está en otro commit, se detiene;
9. sube main y la etiqueta a origin (GitHub, la única forja);
10. hace la versión en GitHub (gh), o reemplaza sus archivos si ya existe; las notas son
   la sección de la versión en CHANGELOG.md, o --notes-file;
11. reúne el depósito para Zenodo en build/zenodo/ (tools/zenodo.py collect --packages:
    el árbol de la etiqueta y los archivos publicados, firmados y comprobados) y, salvo
    con --no-zenodo, lo sube y lo publica con un DOI nuevo (con --zenodo-draft queda
    como borrador); el token, de $ZENODO_TOKEN o del llavero, se revisa al empezar;
12. borra build/release/ y build/zenodo/: GitHub y Zenodo ya tienen esos archivos.

Antes de hacer nada muestra las órdenes y pregunta; --yes no pregunta y --dry-run solo
las muestra.
"""

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.version_info < (3, 14):
    sys.exit("py-abbr needs Python 3.14 or later.")

import build_rpm  # noqa: E402
import build_zip  # noqa: E402

NAME = build_rpm.NAME
RELEASE = ROOT / "build" / "release"
GITHUB = "nivaca/py-abbr"
COPR = "nivaca/py-abbr"


def sh(*cmd: str, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    print("+", shlex.join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=check, text=True, capture_output=capture)


def read(*cmd: str) -> str:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout.strip()


def changelog_notes(version: str) -> str:
    """The section of version in CHANGELOG.md, without its heading."""
    text = (ROOT / "CHANGELOG.md").read_text()
    m = re.search(rf"^## {re.escape(version)}\b.*?\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m[1].strip() if m else ""


class Release:
    def __init__(self, args):
        self.args = args
        self.version = build_rpm.version()
        self.tag = f"v{self.version}"
        self.steps: list[tuple[str, callable]] = []

    def step(self, what: str, action) -> None:
        self.steps.append((what, action))

    # ------------------------------------------------------------ checks

    def check(self) -> None:
        for tool, package in (("rpmbuild", "rpm-build"), ("rpmsign", "rpm-sign"),
                              ("gpg", "gnupg2"), ("git", "git")):
            if not shutil.which(tool):
                sys.exit(f"{tool} is missing: sudo dnf install {package}")
        if self.args.publish and not shutil.which("gh"):
            sys.exit("gh is missing: sudo dnf install gh")
        if not self.args.no_tests and not self.args.no_uv and not shutil.which("uv"):
            sys.exit("uv is missing: install it, or use --no-uv to skip the tests in its "
                     "environment")
        if self.args.publish and not self.args.no_zenodo and not self.args.dry_run and \
                subprocess.run([sys.executable, str(ROOT / "tools" / "zenodo.py"), "check-token"],
                               capture_output=True).returncode != 0:
            sys.exit("the upload to Zenodo needs a token (see tools/zenodo.py check-token); "
                     "--no-zenodo leaves it out")
        if not self.args.no_flatpak and not shutil.which("flatpak-builder"):
            sys.exit("flatpak-builder is missing: sudo dnf install flatpak-builder (or use "
                     "--no-flatpak)")
        if not self.args.no_appimage and not (shutil.which("podman") or shutil.which("docker")):
            sys.exit("the AppImage compiles dbus-python and PyGObject in a container: sudo dnf "
                     "install podman (or use --no-appimage)")
        if self.args.publish and not self.args.no_copr and not shutil.which("copr-cli"):
            sys.exit("copr-cli is missing: sudo dnf install copr-cli (or use --no-copr)")
        self.fingerprint = build_rpm.signing_fingerprint(build_rpm.SIGNING_KEY)
        if self.args.working_tree:
            if self.args.publish:
                sys.exit("--publish publishes HEAD: commit first, and leave out --working-tree")
            return
        if read("git", "branch", "--show-current") != "main":
            sys.exit("not on main")
        if read("git", "status", "--porcelain"):
            sys.exit("there are uncommitted or new files: commit them, or build them "
                     "with --working-tree to try the packages")
        if self.args.publish and not changelog_notes(self.version) and not self.args.notes_file:
            sys.exit(f"CHANGELOG.md has no section for {self.version}")

    # ------------------------------------------------------------ building

    def files(self) -> list[Path]:
        """What is published, signed one by one."""
        # (de build/release/: el paso de Copr vacía build/rpm/)
        rpm = next(RELEASE.glob(f"{NAME}-{self.version}-*.noarch.rpm"))
        files = [RELEASE / rpm.name, RELEASE / f"{NAME}-{self.version}.zip",
                 RELEASE / f"{NAME}-{self.version}.tar.gz"]
        if not self.args.no_appimage:
            files.append(RELEASE / f"{NAME}-{self.version}-x86_64.AppImage")
        if not self.args.no_flatpak:
            files.append(RELEASE / f"{NAME}-{self.version}-x86_64.flatpak")
        return files

    def build(self) -> None:
        if not self.args.no_tests:
            self.step("Run the tests, in parallel",
                      lambda: sh(sys.executable, "tools/test.py"))
            # otra vez sin Qt, como en Copr: las pruebas de las ventanas deben saltarse
            self.step("Run them again without Qt (as on Copr)", self.tests_without_qt)
            if not self.args.no_uv:
                # el entorno del proyecto de uv: sus versiones, de uv.lock
                self.step("Run them again in the uv environment (uv.lock)", self.tests_in_uv)
        self.step("Build, sign and check the RPM",
                  lambda: sh(sys.executable, "build_rpm.py"))
        self.step(f"Gather the RPM, the ZIP and the source in {RELEASE.relative_to(ROOT)}/",
                  self.gather)
        # (sus pruebas, con el Python de cada paquete, salvo con --no-tests)
        check = ["--no-check"] if self.args.no_tests else []
        if not self.args.no_appimage:
            self.step("Make the AppImage (tools/bundle-appimage.py)",
                      lambda: sh(sys.executable, "tools/bundle-appimage.py", "--output",
                                 str(RELEASE), *check))
        if not self.args.no_flatpak:
            self.step("Make the Flatpak (tools/bundle-flatpak.py)",
                      lambda: sh(sys.executable, "tools/bundle-flatpak.py", "--output",
                                 str(RELEASE), *check))
        self.step("Sign them, with SHA256SUMS, and check each signature with the public key",
                  self.sign)
        self.step("Keep the newest RPM, ZIP and .tar.gz in dist/", self.keep)

    def tests_in_uv(self) -> None:
        # --locked: falla si uv.lock ya no corresponde a pyproject.toml
        sh("uv", "sync", "--locked")
        sh("uv", "run", "--locked", "tools/test.py")

    def tests_without_qt(self) -> None:
        print("+ PY_ABBR_QT=none tools/test.py", flush=True)
        subprocess.run([sys.executable, "tools/test.py"], cwd=ROOT, check=True,
                       env={**os.environ, "PY_ABBR_QT": "none"})

    def gather(self) -> None:
        shutil.rmtree(RELEASE, ignore_errors=True)
        RELEASE.mkdir(parents=True)
        rpm_dir = ROOT / "build" / "rpm"
        rpm = next(rpm_dir.glob(f"{NAME}-{self.version}-*.noarch.rpm"))
        shutil.copy2(rpm, RELEASE)
        shutil.copy2(rpm_dir / build_rpm.PUBLIC_KEY.name, RELEASE)
        build_zip.make_zip(self.version, RELEASE / f"{NAME}-{self.version}.zip")
        build_rpm.make_tarball(self.version, RELEASE)
        for f in sorted(RELEASE.iterdir()):
            print(f"  {f.name}  ({f.stat().st_size // 1024} KiB)")

    def sign(self) -> None:
        sh(sys.executable, "tools/sign_release.py", "--key", self.fingerprint,
           "--public", str(RELEASE / build_rpm.PUBLIC_KEY.name),
           "--sums", str(RELEASE / "SHA256SUMS"), *map(str, self.files()))
        # lo mismo que hará quien descargue: sha256sum -c
        subprocess.run(["sha256sum", "--check", "--quiet", "SHA256SUMS"], cwd=RELEASE,
                       check=True)

    def keep(self) -> None:
        for made, pattern in ((self.files()[1], f"{NAME}-*.zip"),
                              (self.files()[2], f"{NAME}-*.tar.gz")):
            build_rpm.keep_in_dist(made, pattern)
        print("dist/:", " ".join(sorted(p.name for p in (ROOT / "dist").iterdir())))

    # ------------------------------------------------------------ publishing

    def published(self) -> list[Path]:
        """Every file that goes to the forges."""
        signed = self.files() + [RELEASE / "SHA256SUMS"]
        return (signed + [Path(f"{p}.asc") for p in signed]
                + [RELEASE / build_rpm.PUBLIC_KEY.name])

    def publish(self) -> None:
        # siempre en este orden: Copr, GitHub, Zenodo
        if not self.args.no_copr:
            # Copr compila el RPM de código para cada Fedora del proyecto y lo firma con
            # su propia clave; copr-cli espera hasta que termina, y un fallo lo detiene todo
            self.step(f"Copr: build the source RPM for every Fedora of {COPR}",
                      lambda: sh(sys.executable, "build_rpm.py", "--copr", COPR))
        self.step(f"Tag HEAD as {self.tag}, signed, and verify the tag", self.make_tag)
        self.step(f"Push main and {self.tag} to origin (GitHub)",
                  lambda: (sh("git", "push", "origin", "main"),
                           sh("git", "push", "origin", self.tag)))
        self.step("GitHub: make the release, or replace its files", self.github)
        if not self.args.no_zenodo:
            zenodo = [sys.executable, "tools/zenodo.py"]
            self.step("Zenodo: collect the deposit in build/zenodo/, signed and checked",
                      lambda: sh(*zenodo, "collect", "--tag", self.tag, "--packages"))
            self.step("Zenodo: upload the deposit" + (" as a draft (not published)"
                                                       if self.args.zenodo_draft
                                                       else " and publish it (a new DOI)"),
                      lambda: sh(*zenodo, "upload",
                                 *([] if self.args.zenodo_draft else ["--publish"])))
        self.step(f"Delete {RELEASE.relative_to(ROOT)}/ and build/zenodo/ (GitHub and Zenodo "
                  "have them)",
                  lambda: (shutil.rmtree(RELEASE),
                           shutil.rmtree(ROOT / "build" / "zenodo", ignore_errors=True)))

    def notes(self) -> Path:
        path = RELEASE / "NOTES.md"
        if self.args.notes_file:
            shutil.copy(self.args.notes_file, path)
        else:
            path.write_text(changelog_notes(self.version) + "\n")
        return path

    def make_tag(self) -> None:
        head = read("git", "rev-parse", "HEAD")
        tagged = read("git", "rev-parse", "--verify", "--quiet", f"{self.tag}^{{commit}}")
        if tagged and tagged != head:
            sys.exit(f"{self.tag} is already on another commit ({tagged[:10]})")
        if not tagged:
            sh("git", "tag", "--sign", "--local-user", self.fingerprint,
               "-m", f"{NAME} {self.version}", self.tag)
        sh("git", "tag", "--verify", self.tag)

    def github(self) -> None:
        files = [str(p) for p in self.published()]
        if sh("gh", "release", "view", self.tag, "--repo", GITHUB, check=False,
              capture=True).returncode == 0:
            sh("gh", "release", "upload", self.tag, *files, "--clobber", "--repo", GITHUB)
        else:
            sh("gh", "release", "create", self.tag, *files, "--repo", GITHUB,
               "--title", f"{NAME} {self.version}", "--notes-file", str(self.notes()),
               "--verify-tag")

    # ------------------------------------------------------------ running

    def run(self) -> int:
        self.check()
        self.build()
        if self.args.publish:
            self.publish()
        where = "the working tree (not committed)" if self.args.working_tree else "HEAD"
        print(f"{NAME} {self.version}, from {where}, signed by {self.fingerprint}:")
        for n, (what, _) in enumerate(self.steps, 1):
            print(f"  {n}. {what}")
        if self.args.dry_run:
            return 0
        if not self.args.yes and input("Go on? [y/N] ").strip().lower() not in ("y", "yes"):
            return 1
        for n, (what, action) in enumerate(self.steps, 1):
            print(f"\n== {n}. {what}", flush=True)
            action()
        print(f"\nDone: {NAME} {self.version}"
              + ("" if self.args.publish else f", in {RELEASE.relative_to(ROOT)}/ and dist/"))
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tools/release.py",
                                 description="Build the signed packages of a release of "
                                             "py-abbr, and publish them if asked.")
    ap.add_argument("--working-tree", action="store_true",
                    help="build from the files as they are, also uncommitted (to try them)")
    ap.add_argument("--publish", action="store_true",
                    help="also tag, push, make the release on GitHub and deposit it on "
                         "Zenodo")
    ap.add_argument("--notes-file", metavar="FILE",
                    help="release notes (default: the version's section of CHANGELOG.md)")
    ap.add_argument("--no-tests", action="store_true", help="don't run the tests")
    ap.add_argument("--no-uv", action="store_true",
                    help="don't run the tests in the uv environment (it needs the -devel "
                         "packages of D-Bus, GObject Introspection and cairo)")
    ap.add_argument("--no-appimage", action="store_true", help="without the AppImage")
    ap.add_argument("--no-flatpak", action="store_true", help="without the Flatpak")
    ap.add_argument("--no-copr", action="store_true",
                    help="with --publish: don't send the build to Copr")
    ap.add_argument("--no-zenodo", action="store_true",
                    help="with --publish: don't upload the deposit to Zenodo")
    ap.add_argument("--zenodo-draft", action="store_true",
                    help="with --publish: leave the Zenodo deposit as a draft, to publish "
                         "later with tools/zenodo.py publish")
    ap.add_argument("-n", "--dry-run", action="store_true", help="only show the steps")
    ap.add_argument("-y", "--yes", action="store_true", help="don't ask before starting")
    return Release(ap.parse_args(argv)).run()


if __name__ == "__main__":
    sys.exit(main())
