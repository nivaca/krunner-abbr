#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Hace el Flatpak de py-abbr, en un solo archivo:

    python3 tools/bundle-flatpak.py [-o CARPETA] [--no-check]

El resultado es build/release/py-abbr-VERSIÓN-x86_64.flatpak (--output da otra carpeta),
que se instala con `flatpak install --user ARCHIVO`; el runtime, org.freedesktop.Platform
26.08 (con Python 3.14), lo trae Flatpak de Flathub, pues el archivo dice dónde está.

Pasos:

1. copia packaging/flatpak/io.github.nivaca.AbbrApp.yml a build/flatpak/, con la carpeta
   py-abbr/ (los archivos del código, los mismos del RPM: build_rpm.source_files) y
   python3-modules.json: PyQt6, PyYAML, dbus-python y PyGObject en las versiones de
   uv.lock, con la dirección y el sha256 que allí dice; meson-python, para compilar los
   dos últimos, en la versión de BUILD_WHEELS (su sha256 lo da PyPI);
2. flatpak-builder lo construye en build/flatpak/app (y el repositorio en
   build/flatpak/repo), sin red; el SDK se instala de Flathub la primera vez;
3. salvo con --no-check, corre las pruebas del programa (tools/test.py) dentro del
   Flatpak, con su Python y sus bibliotecas, y `py-abbr --expand ex isod` con una carpeta
   personal vacía;
4. flatpak build-bundle hace el archivo .flatpak.

Necesita flatpak y flatpak-builder (sudo dnf install flatpak-builder), y la red para
descargar las fuentes la primera vez.
"""

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.version_info < (3, 14):
    sys.exit("py-abbr needs Python 3.14 or later.")

import build_rpm  # noqa: E402

APP_ID = "io.github.nivaca.AbbrApp"
ARCH = "x86_64"
WORK = ROOT / "build" / "flatpak"
RELEASE = ROOT / "build" / "release"
MANIFEST = ROOT / "packaging" / "flatpak" / f"{APP_ID}.yml"
FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
# the runtime's Python, for the wheels' tags (cp314) and the folder site-packages
PYTHON_TAG = "cp314"

# lo que se instala de uv.lock: ruedas ya hechas, o el código para compilarlo
WHEELS = ("pyqt6", "pyqt6-qt6", "pyqt6-sip", "pyyaml")
SDISTS = ("dbus-python", "pygobject")
# para compilar dbus-python y PyGObject (el SDK trae meson y ninja, no meson-python ni
# el patchelf que este usa); se quitan del Flatpak al terminar
BUILD_WHEELS = {"meson-python": "0.22.1", "pyproject-metadata": "0.12.1", "patchelf": "0.19.3.0"}


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def name(version: str) -> str:
    return f"{build_rpm.NAME}-{version}-{ARCH}.flatpak"


# ---------------------------------------------------------------- the sources


def locked() -> dict[str, dict]:
    """The packages of uv.lock, by name."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    return {p["name"]: p for p in lock["package"]}


def wheel_ok(filename: str) -> bool:
    """Whether a wheel runs on the runtime: x86_64 glibc, and CPython 3.14 or any Python 3."""
    parts = filename.removesuffix(".whl").split("-")
    python, abi, platform = parts[-3], parts[-2], parts[-1]
    if not any(p.startswith(("manylinux", "linux")) and p.endswith(ARCH)
               for p in platform.split(".")) and platform != "any":
        return False
    if abi == "abi3":
        return python.startswith("cp3")
    return python in (PYTHON_TAG, "py3") and abi in (PYTHON_TAG, "none")


def file_source(url: str, sha256: str) -> dict:
    return {"type": "file", "url": url, "sha256": sha256.removeprefix("sha256:")}


def lock_sources() -> tuple[list[dict], list[dict]]:
    """The wheels and the source archives (sdists) of uv.lock, as flatpak-builder sources."""
    packages = locked()
    wheels, sdists = [], []
    for pkg in WHEELS:
        found = [w for w in packages[pkg].get("wheels", [])
                 if wheel_ok(w["url"].rsplit("/", 1)[1])]
        if not found:
            raise OSError(f"uv.lock has no wheel of {pkg} for {PYTHON_TAG} on {ARCH}")
        # (la etiqueta manylinux más nueva primero no importa: el runtime tiene glibc 2.42)
        wheels.append(file_source(found[0]["url"], found[0]["hash"]))
    for pkg in SDISTS:
        sdist = packages[pkg]["sdist"]
        sdists.append(file_source(sdist["url"], sdist["hash"]))
    return wheels, sdists


def pypi_wheel(project: str, version: str) -> dict:
    """The wheel of project version for any Python 3 (pure, or for x86_64 Linux), with
    the sha256 PyPI gives."""
    url = f"https://pypi.org/pypi/{project}/{version}/json"
    with urllib.request.urlopen(url, timeout=60) as r:
        files = json.load(r)["urls"]
    for f in files:
        if f["filename"].endswith(".whl") and wheel_ok(f["filename"]):
            return file_source(f["url"], f["digests"]["sha256"])
    raise OSError(f"PyPI has no wheel of {project} {version}")


def python_module() -> dict:
    """The module that installs the Python packages, for python3-modules.json."""
    wheels, sdists = lock_sources()
    tools = [pypi_wheel(p, v) for p, v in BUILD_WHEELS.items()]
    pip = ("pip3 install --verbose --prefix=/app --root=/ --no-index "
           '--find-links="file://${PWD}" --no-deps --no-build-isolation')
    filename = lambda s: s["url"].rsplit("/", 1)[1]  # noqa: E731
    commands = [
        # primero meson-python, que necesitan dbus-python y PyGObject para compilarse
        f"{pip} {' '.join(filename(s) for s in tools)}",
        f"{pip} {' '.join(filename(s) for s in wheels)}",
        f"{pip} {filename(sdists[0])}",
        # sin pycairo: py-abbr no dibuja con cairo
        f"{pip} -Csetup-args=-Dpycairo=disabled -Csetup-args=-Dtests=false {filename(sdists[1])}",
    ]
    return {
        "name": "python3-modules",
        "buildsystem": "simple",
        "build-commands": commands,
        "sources": tools + wheels + sdists,
        # meson-python solo hacía falta para compilar
        "cleanup": ["/bin/patchelf", "/lib/python3.*/site-packages/patchelf*",
                    "/lib/python3.*/site-packages/mesonpy",
                    "/lib/python3.*/site-packages/meson_python-*",
                    "/lib/python3.*/site-packages/pyproject_metadata*",
                    "/include", "/lib/pkgconfig", "/share/pkgconfig"],
    }


def release_date(version: str) -> str:
    """The date of version in CHANGELOG.md ("## 4.8.0 — 2026-12-03"), or today's."""
    text = (ROOT / "CHANGELOG.md").read_text()
    m = re.search(rf"^## {re.escape(version)} — (\d{{4}}-\d\d-\d\d)", text, re.M)
    return m[1] if m else datetime.date.today().isoformat()


def prepare(version: str) -> Path:
    """build/flatpak/ with the manifest, python3-modules.json and the source in py-abbr/."""
    for sub in ("py-abbr", "app"):
        shutil.rmtree(WORK / sub, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    manifest = WORK / MANIFEST.name
    shutil.copy2(MANIFEST, manifest)
    (WORK / "python3-modules.json").write_text(json.dumps(python_module(), indent=2) + "\n")
    src = WORK / "py-abbr"
    for f in build_rpm.source_files():
        (src / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, src / f)
    metainfo = src / "packaging" / "flatpak" / f"{APP_ID}.metainfo.xml"
    metainfo.write_text(metainfo.read_text().replace("@VERSION@", version)
                        .replace("@DATE@", release_date(version)))
    return manifest


# ---------------------------------------------------------------- building


def run(*cmd, **kw) -> subprocess.CompletedProcess:
    say("+ " + " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def build(manifest: Path) -> None:
    run("flatpak-builder", "--user", "--force-clean", "--install-deps-from=flathub",
        "--disable-rofiles-fuse", f"--state-dir={WORK / 'state'}", f"--repo={WORK / 'repo'}",
        WORK / "app", manifest)


def check(manifest: Path, version: str) -> None:
    """The tests inside the Flatpak, then a run as a new user would make it."""
    say("Running the tests inside the Flatpak ...")
    # (la carpeta del proyecto se ve dentro: el Flatpak tiene --filesystem=host)
    run("flatpak-builder", "--run", WORK / "app", manifest,
        "sh", "-c", f'cd "{ROOT}" && QT_QPA_PLATFORM=offscreen python3 tools/test.py')
    # una carpeta personal vacía, dentro del sandbox (con otro HOME, flatpak-builder no
    # hallaría el SDK, que está en la del usuario)
    empty_home = ('export HOME="$(mktemp -d)"; unset HOST_XDG_CONFIG_HOME HOST_XDG_DATA_HOME '
                  'HOST_XDG_STATE_HOME HOST_XDG_CACHE_HOME; py-abbr --expand ex isod')
    r = run("flatpak-builder", "--run", WORK / "app", manifest, "sh", "-c", empty_home,
            capture_output=True, text=True)
    if "isod:" not in r.stdout:
        raise OSError(f"py-abbr --expand ex isod gave nothing:\n{r.stdout}{r.stderr}")
    say(f"The Flatpak runs: {r.stdout.strip().splitlines()[0]}")


def bundle(output: Path, version: str) -> Path:
    path = output / name(version)
    tmp = path.with_name(path.name + ".tmp")
    run("flatpak", "build-bundle", f"--runtime-repo={FLATHUB}", f"--arch={ARCH}",
        WORK / "repo", tmp, APP_ID)
    os.replace(tmp, path)
    return path


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="tools/bundle-flatpak.py",
                                 description="Make py-abbr's Flatpak, as one .flatpak file.")
    ap.add_argument("-o", "--output", type=Path, help="the folder to write it in "
                    "(default: build/release/)")
    ap.add_argument("--no-check", action="store_true",
                    help="without running the tests inside the Flatpak")
    args = ap.parse_args(argv)
    for tool, package in (("flatpak", "flatpak"), ("flatpak-builder", "flatpak-builder")):
        if not shutil.which(tool):
            sys.exit(f"{tool} is missing: sudo dnf install {package}")
    version = build_rpm.version()
    output = (args.output or RELEASE).resolve()
    output.mkdir(parents=True, exist_ok=True)
    try:
        manifest = prepare(version)
        build(manifest)
        if not args.no_check:
            check(manifest, version)
        path = bundle(output, version)
    except (OSError, subprocess.CalledProcessError, KeyError) as e:
        sys.exit(f"bundle-flatpak.py: {e}")
    print(f"Wrote {path} ({path.stat().st_size / 1e6:.1f} MB).")


if __name__ == "__main__":
    main()
