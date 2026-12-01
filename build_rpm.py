#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Build the Fedora package (RPM) of krunner-abbr.

    ./build_rpm.py                      # source and binary RPM in build/rpm/
    ./build_rpm.py --srpm               # only the source RPM (what Copr needs)
    ./build_rpm.py --mock fedora-44-x86_64   # rebuild in a clean mock chroot
    ./build_rpm.py --copr nivaca/krunner-abbr  # send the source RPM to Copr

The version comes from __version__ in krunner_abbr.py. The sources are the files of the
git working tree (also the ones not committed yet, but not the ignored ones), so you can
test a package before committing.

Every RPM is signed with the project's key, SIGNING_KEY below (or $SIGNING_KEY, for an
exceptional build), and then checked as dnf would check it: in an RPM database of its
own that has only the public key exported next to the packages
(build/rpm/RPM-GPG-KEY-krunner-abbr). The build stops if a package does not verify.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

if sys.version_info < (3, 14):
    sys.exit("krunner-abbr needs Python 3.14 or later.")

HERE = Path(__file__).resolve().parent
NAME = "krunner-abbr"
BUILD = HERE / "build"
# la clave de firma del proyecto (Nicolas Vaughan, RPM signing, ed25519, 2026), la misma en
# todas las máquinas del autor; su parte pública está en packaging/RPM-GPG-KEY-krunner-abbr
SIGNING_KEY = os.environ.get("SIGNING_KEY") or "81870643CA221AF90C30554EBE6832CD35994948"
PUBLIC_KEY = HERE / "packaging" / f"RPM-GPG-KEY-{NAME}"
AUTHOR = "Nicolas Vaughan <nicolasvaughan@proton.me>"
PRIVATE_KEY_RE = re.compile(rb"-----BEGIN ([A-Z]+ )*PRIVATE KEY( BLOCK)?-----")
SKIP = re.compile(r"(^|/)(__pycache__|build|dist)(/|$)|\.pyc$")


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd))
    return subprocess.run(cmd, check=True, **kw)


def need(tool: str, package: str) -> None:
    if not shutil.which(tool):
        sys.exit(f"{tool} is missing: sudo dnf install {package}")


def version() -> str:
    m = re.search(r'^__version__ = "([^"]+)"', (HERE / "krunner_abbr.py").read_text(), re.M)
    if not m:
        sys.exit("no __version__ in krunner_abbr.py")
    return m[1]


def source_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=HERE, capture_output=True, text=True, check=True).stdout
    return sorted(f for f in out.splitlines() if not SKIP.search(f) and (HERE / f).is_file())


def make_tarball(ver: str, dest: Path) -> Path:
    files = source_files()
    # un archivo nuevo también se empaqueta: una clave secreta exportada en la carpeta
    # quedaría en el RPM de código, para cualquiera
    secret = [f for f in files if PRIVATE_KEY_RE.search((HERE / f).read_bytes())]
    if secret:
        sys.exit(f"refusing to pack a private key: {' '.join(secret)}")
    tarball = dest / f"{NAME}-{ver}.tar.gz"
    with tarfile.open(tarball, "w:gz") as tar:
        for f in files:
            tar.add(HERE / f, arcname=f"{NAME}-{ver}/{f}")
    return tarball


def signing_fingerprint(key: str) -> str:
    """The fingerprint of key's usable secret key in gpg; exits if there is none."""
    out = subprocess.run(["gpg", "--batch", "--with-colons", "--list-secret-keys", key],
                         capture_output=True, text=True).stdout
    usable = False
    for line in out.splitlines():
        fields = line.split(":")
        if fields[0] == "sec":  # revoked, expired, invalid or disabled keys don't count
            usable = not any(c in fields[1] for c in "reid")
        elif fields[0] == "fpr" and usable:
            return fields[9]
    sys.exit(f"no secret key matching {key} in gpg: import the signing key on this machine")


def sign_rpms(rpms: list[Path], fingerprint: str, out: Path) -> Path:
    """Sign rpms, export the public key to out, and check every package with only it."""
    run(["rpmsign", "--define", f"_gpg_name {fingerprint}", "--addsign", *map(str, rpms)])
    public = out / PUBLIC_KEY.name
    public.write_bytes(subprocess.run(["gpg", "--batch", "--armor", "--export", fingerprint],
                                      capture_output=True, check=True).stdout)
    # la clave que se publica es la del proyecto, la de packaging/
    if fingerprint == SIGNING_KEY and PUBLIC_KEY.exists():
        shipped = subprocess.run(["gpg", "--batch", "--with-colons", "--show-keys",
                                  str(PUBLIC_KEY)], capture_output=True, text=True).stdout
        if f"fpr:::::::::{fingerprint}:" not in shipped:
            sys.exit(f"{PUBLIC_KEY.name} is not the key that signed ({fingerprint})")
    # como lo comprobará dnf: una base de RPM propia, con solo la clave exportada
    with tempfile.TemporaryDirectory(prefix="rpmkeys-") as db:
        check = ["--dbpath", db, "--define", "_keyring fs",
                 "--define", f"_keyringpath {db}/pubkeys/"]
        subprocess.run(["rpmkeys", *check, "--import", str(public)], check=True)
        for rpm in rpms:
            done = subprocess.run(["rpmkeys", *check, "-K", str(rpm)], capture_output=True,
                                  text=True)
            if done.returncode != 0 or "digests signatures OK" not in done.stdout:
                sys.exit(f"{rpm.name} does not verify with the exported key: "
                         f"{(done.stdout + done.stderr).strip()}")
    print(f"Signed and verified ({fingerprint}):", " ".join(r.name for r in rpms))
    return public


def keep_in_dist(made: Path, pattern: str, root: Path = HERE) -> Path:
    """Copy MADE to dist/, deleting the older files of PATTERN there."""
    # dist/ guarda solo lo más reciente de cada clase: el .rpm, el .tar.gz y el .zip.
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    for old in dist.glob(pattern):
        if old.name != made.name:
            old.unlink()
    shutil.copy2(made, dist / made.name)
    return dist / made.name


def make_spec(ver: str, release: str, dest: Path) -> Path:
    date = datetime.now().strftime("%a %b %d %Y")
    changelog = f"* {date} {AUTHOR} - {ver}-{release}\n- Build from the git working tree"
    spec = (HERE / "packaging" / f"{NAME}.spec.in").read_text()
    spec = spec.replace("@VERSION@", ver).replace("@RELEASE@", release)
    spec = spec.replace("@CHANGELOG@", changelog)
    path = dest / f"{NAME}.spec"
    path.write_text(spec)
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--release", default="1", help="RPM release number (default 1)")
    ap.add_argument("--srpm", action="store_true", help="build only the source RPM")
    ap.add_argument("--mock", metavar="CHROOT",
                    help="rebuild the source RPM with mock, e.g. fedora-44-x86_64")
    ap.add_argument("--copr", metavar="PROJECT",
                    help="submit the source RPM to Copr, e.g. nivaca/krunner-abbr")
    args = ap.parse_args()

    need("rpmbuild", "rpm-build")
    need("rpmsign", "rpm-sign")
    need("gpg", "gnupg2")
    # la firma se comprueba antes de compilar: si falta la clave, cuesta segundos
    fingerprint = signing_fingerprint(SIGNING_KEY)
    if args.mock:
        need("mock", "mock")
    if args.copr:
        need("copr-cli", "copr-cli")

    ver = version()
    top = BUILD / "rpmbuild"
    shutil.rmtree(top, ignore_errors=True)
    for d in ("SOURCES", "SPECS", "BUILD", "RPMS", "SRPMS"):
        (top / d).mkdir(parents=True)
    tarball = make_tarball(ver, top / "SOURCES")
    spec = make_spec(ver, args.release, top / "SPECS")
    print(f"{NAME} {ver}-{args.release}: {len(source_files())} files in {tarball.name}")

    only_source = args.srpm or args.mock or args.copr
    run(["rpmbuild", "--define", f"_topdir {top}", "-bs" if only_source else "-ba", str(spec)])

    out = BUILD / "rpm"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for rpm in top.glob("*RPMS/**/*.rpm"):
        shutil.copy2(rpm, out)
    sign_rpms(sorted(out.glob("*.rpm")), fingerprint, out)
    srpm = next(out.glob("*.src.rpm"))

    if args.mock:
        run(["mock", "-r", args.mock, "--rebuild", str(srpm), "--resultdir", str(out)])
    if args.copr:
        run(["copr-cli", "build", args.copr, str(srpm)])

    # The newest binary RPM goes to dist/ too, in place of the older ones (the packages
    # stay in build/rpm/ as well), and so does the source tarball: dist/ keeps the newest
    # .rpm, .tar.gz and .zip (build_zip.py copies the zip).
    if not only_source:
        print("Copied to dist/:", keep_in_dist(tarball, f"{NAME}-*.tar.gz").name)
    binary = sorted(r for r in out.glob("*.rpm") if not r.name.endswith(".src.rpm"))
    if binary:
        dist = HERE / "dist"
        dist.mkdir(exist_ok=True)
        for old in dist.glob(f"{NAME}-*.rpm"):
            if not old.name.endswith(".src.rpm"):
                old.unlink()
        for rpm in binary:
            shutil.copy2(rpm, dist)
        print("Copied to", dist, ":", " ".join(r.name for r in binary))

    print("\nPackages in", out)
    for rpm in sorted(out.glob("*.rpm")):
        print("  ", rpm.name)
    binary = [r for r in out.glob("*.noarch.rpm")]
    if binary:
        print(f"\nInstall it with:  sudo dnf install {binary[0]}")


if __name__ == "__main__":
    main()
