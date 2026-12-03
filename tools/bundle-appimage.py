#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Hace la AppImage de py-abbr, para Linux:

    python3 tools/bundle-appimage.py [-o CARPETA] [--python APPIMAGE] [--appimagetool APPIMAGE]
                                     [--no-check]

El resultado es build/release/py-abbr-VERSIÓN-x86_64.AppImage (--output da otra carpeta).
Lleva un Python 3.14 propio (uno reubicable del proyecto python-appimage,
https://github.com/niess/python-appimage) con PyQt6, PyYAML, dbus-python y PyGObject
instalados, en las versiones de uv.lock. Corre en un Linux con glibc 2.39 y GLib 2.80 o
posteriores (Ubuntu 24.04, Debian 13, Fedora 40 y siguientes):

    py-abbr.AppImage app            la ventana (también sin argumentos)
    py-abbr.AppImage install        el complemento de KRunner, la entrada del menú y el
                                    atajo, que apuntan a la AppImage (install.sh)
    py-abbr.AppImage uninstall      los quita (uninstall.sh)
    py-abbr.AppImage settings       el diálogo de configuración
    py-abbr.AppImage runner         el servicio de KRunner (así lo arranca D-Bus)
    py-abbr.AppImage --list         lo demás va a py_abbr.py, como con el RPM

dbus-python y PyGObject no tienen ruedas en PyPI: se compilan en un contenedor de Ubuntu
24.04 (docker o podman), con el Python de la AppImage, y la AppImage lleva además
libgirepository-2.0 y los typelib de GLib de ese Ubuntu; la GLib, libdbus y lo demás son
los del sistema. PyQt6 trae su propio Qt.

Lo que necesita se descarga la primera vez y se guarda en ~/.cache/py-abbr-build: el
Python, appimagetool (https://github.com/AppImage/appimagetool) y las ruedas compiladas.
Salvo con --no-check, al final corre las pruebas del programa con el Python de la AppImage
y la AppImage misma (--expand ex isod) con una carpeta personal vacía.
"""

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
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
RELEASE = ROOT / "build" / "release"
PYTHON = "3.14"
PYTHON_RELEASES = "https://api.github.com/repos/niess/python-appimage/releases/tags/python{version}"
MANYLINUX = ("manylinux_2_28", "manylinux2014")
APPIMAGETOOL = (f"https://github.com/AppImage/appimagetool/releases/download/continuous/"
                f"appimagetool-{ARCH}.AppImage")
# el sistema donde se compilan dbus-python y PyGObject: GLib 2.80, glibc 2.39 (cairo
# solo porque PyGObject compila pycairo para construirse, aunque luego no lo use)
BUILDER_IMAGE = "docker.io/library/ubuntu:24.04"
BUILDER_PACKAGES = ("build-essential", "pkg-config", "patchelf", "libdbus-1-dev", "libcairo2-dev",
                    "libglib2.0-dev", "libgirepository-2.0-dev", "gir1.2-glib-2.0")
# los typelib que usa py-abbr (GLib), con los que estos necesitan
TYPELIBS = ("GLib-2.0", "GLibUnix-2.0", "GObject-2.0", "GModule-2.0", "Gio-2.0", "GioUnix-2.0")

WHEELS = ("pyqt6", "pyqt6-qt6", "pyqt6-sip", "pyyaml")
SDISTS = ("dbus-python", "pygobject")

# Qt parts py-abbr does not use, left out to make the AppImage smaller
PRUNE_GLOBS = ["PyQt6/Qt6/qml", "PyQt6/Qt6/lib/libQt6Quick*", "PyQt6/Qt6/lib/libQt6Qml*",
               "PyQt6/Qt6/lib/libQt6Pdf*", "PyQt6/Qt6/lib/libQt6Designer*",
               "PyQt6/Qt6/lib/libQt6ShaderTools*", "PyQt6/Qt6/lib/libQt6Sensors*",
               "PyQt6/Qt6/lib/libQt6Multimedia*", "PyQt6/Qt6/lib/libQt6SpatialAudio*",
               "PyQt6/Qt6/lib/libQt6Bluetooth*", "PyQt6/Qt6/lib/libQt6Nfc*",
               "PyQt6/Qt6/lib/libQt6Positioning*", "PyQt6/Qt6/lib/libQt6WebChannel*",
               "PyQt6/Qt6/lib/libQt6Test*", "PyQt6/Qt6/lib/libQt6Help*",
               "PyQt6/Qt6/lib/libQt6RemoteObjects*", "PyQt6/Qt6/lib/libQt6SerialPort*",
               "PyQt6/Qt6/plugins/designer", "PyQt6/Qt6/plugins/qmltooling",
               "PyQt6/Qt6/plugins/multimedia", "PyQt6/Qt6/plugins/sensors",
               "PyQt6/Qt6/plugins/position", "PyQt6/Qt6/plugins/sqldrivers",
               "PyQt6/Qt6/plugins/renderers", "PyQt6/Qt6/plugins/assetimporters",
               "PyQt6/Qt6/plugins/scenegraph", "PyQt6/Qt6/plugins/qmllint",
               "PyQt6/Qt6/translations/designer_*", "PyQt6/Qt6/translations/linguist_*",
               "PyQt6/Qt6/translations/assistant_*", "PyQt6/Qt6/translations/qt_help_*",
               "PyQt6/Qt6/translations/qtmultimedia_*", "PyQt6/Qt6/translations/qtdeclarative_*",
               "PyQt6/Qt6/translations/qtwebengine_*", "PyQt6/Qt6/translations/qtserialport_*",
               "PyQt6/Qt6/translations/qtlocation_*", "PyQt6/Qt6/translations/qtconnectivity_*",
               "PyQt6/QtQuick*", "PyQt6/QtQml*", "PyQt6/QtPdf*", "PyQt6/QtDesigner*",
               "PyQt6/QtMultimedia*", "PyQt6/QtSensors*", "PyQt6/QtBluetooth*", "PyQt6/QtNfc*",
               "PyQt6/QtPositioning*", "PyQt6/QtWebChannel*", "PyQt6/QtTest*", "PyQt6/QtHelp*",
               "PyQt6/QtRemoteObjects*", "PyQt6/QtSerialPort*", "PyQt6/QtSpatialAudio*",
               "PyQt6/QtTextToSpeech*", "PyQt6/Qt6/lib/libQt6TextToSpeech*",
               "PyQt6/Qt6/plugins/texttospeech", "PyQt6/bindings", "PyQt6/uic", "PyQt6/lupdate",
               "PyQt6/*.pyi"]

# lo que va del código en usr/share/py-abbr (install.sh lee packaging/ y el ejemplo)
PROGRAM = ["py_abbr*.py", "py_abbr_fcitx.lua", "abbreviations.toml", "install.sh",
           "uninstall.sh", "LICENSE", "packaging/krunner-abbr.desktop",
           "packaging/io.github.nivaca.AbbrApp.desktop", "packaging/io.github.nivaca.AbbrApp.svg",
           "packaging/py-abbr.kksrc"]

# %(python)s: the interpreter, relative to the AppDir
APPRUN = r"""#!/bin/bash
#  py-abbr in an AppImage (made by tools/bundle-appimage.py)
ROOT="$(dirname "$(readlink -f -- "$0")")"
export APPDIR="${APPDIR:-$ROOT}"
PYTHON="$APPDIR/%(python)s"
SHARE="$APPDIR/usr/share/py-abbr"
#  los typelib de GLib que lleva la AppImage (los de cada sistema están en otra carpeta)
export GI_TYPELIB_PATH="$APPDIR/usr/lib/girepository-1.0${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
#  -s: not the user's site-packages; -B: the AppImage cannot be written to (as flags, not
#  variables, so the programs py-abbr runs don't get them)
case "${1:-}" in
    "" ) exec "$PYTHON" -s -B "$SHARE/py_abbr_app.py" ;;
    app) shift; exec "$PYTHON" -s -B "$SHARE/py_abbr_app.py" "$@" ;;
    settings) exec "$PYTHON" -s -B "$SHARE/py_abbr_settings.py" ;;
    #  the KRunner service, as D-Bus starts it (install writes "runner" in its file)
    runner) shift; exec "$PYTHON" -s -B "$SHARE/py_abbr.py" "$@" ;;
    #  KRunner, the menu and the shortcut, with this file's path in them
    install) shift; PY_ABBR_COMMAND="${APPIMAGE:-$0}" PY_ABBR_PYTHON="$PYTHON" \
                 exec bash "$SHARE/install.sh" "$@" ;;
    uninstall) shift; exec bash "$SHARE/uninstall.sh" "$@" ;;
esac
exec "$PYTHON" -s -B "$SHARE/py_abbr.py" "$@"
"""

# en el contenedor: los paquetes para compilar, luego las ruedas, con libgirepository
# junto a _gi (por RUNPATH) y los typelib en /out
BUILDER_SCRIPT = r"""set -euo pipefail
#  the files go back to the user also when something fails
trap 'chown -R %(owner)s /out' EXIT
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates %(packages)s >/dev/null
PY=$(ls /python/opt/python3*/bin/python3.* | grep -v config | head -1)
"$PY" -s -m pip wheel --no-deps --require-hashes --disable-pip-version-check -q \
    -r /out/sdists.txt -w /out/wheels \
    -Csetup-args=-Dpycairo=disabled -Csetup-args=-Dtests=false
mkdir -p /out/lib/girepository-1.0
cp -L /usr/lib/x86_64-linux-gnu/libgirepository-2.0.so.0 /out/lib/
for t in %(typelibs)s; do
    cp /usr/lib/x86_64-linux-gnu/girepository-1.0/$t.typelib /out/lib/girepository-1.0/
done
"""


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def name(version: str) -> str:
    return f"{build_rpm.NAME}-{version}-{ARCH}.AppImage"


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    path = base / "py-abbr-build"
    path.mkdir(parents=True, exist_ok=True)
    return path


def download(url: str, path: Path) -> Path:
    """Download url into path (unless it is there already)."""
    if not path.is_file():
        say(f"Downloading {url} ...")
        tmp = path.with_name(path.name + ".tmp")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(tmp, path)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def gh_token() -> str:
    """The token of gh's session ('' without gh): the API allows more queries with it."""
    if not shutil.which("gh"):
        return ""
    r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def python_appimage(version: str) -> Path:
    """The Python AppImage of version, for the newest manylinux there is one for."""
    url = PYTHON_RELEASES.format(version=version)
    tag = "cp" + version.replace(".", "")
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or gh_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
            assets = json.load(r)["assets"]
    except OSError as e:
        # sin la API (sin red, o su límite agotado): la ya descargada, si la hay
        for manylinux in MANYLINUX:
            cached = sorted(cache_dir().glob(f"*-{tag}-{tag}-{manylinux}_{ARCH}.AppImage"))
            if cached:
                say(f"GitHub's API failed ({e}): using {cached[-1].name}, downloaded before.")
                return cached[-1]
        raise
    for manylinux in MANYLINUX:
        end = f"-{tag}-{tag}-{manylinux}_{ARCH}.AppImage"  # (not the free-threaded cp3XXt)
        found = [a["browser_download_url"] for a in assets if a["name"].endswith(end)]
        if found:
            return download(found[0], cache_dir() / found[0].rsplit("/", 1)[1])
    raise OSError(f"there is no Python {version} AppImage at {url}")


# ---------------------------------------------------------------- uv.lock


def requirements(names) -> str:
    """Lines for pip with --require-hashes: name==version and every hash of uv.lock."""
    packages = {p["name"]: p for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"]}
    lines = []
    for n in names:
        p = packages[n]
        hashes = [w["hash"] for w in p.get("wheels", [])]
        if "sdist" in p:
            hashes.append(p["sdist"]["hash"])
        lines.append(f"{n}=={p['version']} " + " ".join(f"--hash={h}" for h in hashes))
    return "\n".join(lines) + "\n"


def lock_key() -> str:
    """The versions of the compiled packages, to keep their wheels in the cache."""
    packages = {p["name"]: p for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"]}
    return "-".join(f"{n}{packages[n]['version']}" for n in SDISTS)


# ---------------------------------------------------------------- compiled parts


def container_tool() -> str:
    for tool in ("podman", "docker"):
        if shutil.which(tool):
            return tool
    raise OSError("dbus-python and PyGObject are compiled in a container: install podman or "
                  "docker")


def compiled_parts(appdir: Path) -> Path:
    """The wheels of dbus-python and PyGObject, libgirepository and the typelibs, made in a
    container with the AppImage's Python; kept in the cache for the same versions."""
    out = cache_dir() / f"compiled-{PYTHON}-{lock_key()}"
    if (out / "lib" / "libgirepository-2.0.so.0").is_file() and len(list(out.glob("wheels/*.whl"))) == 2:
        say(f"Using the compiled dbus-python and PyGObject of {out}")
        return out
    shutil.rmtree(out, ignore_errors=True)
    (out / "wheels").mkdir(parents=True)
    (out / "sdists.txt").write_text(requirements(SDISTS))
    script = BUILDER_SCRIPT % {"packages": " ".join(BUILDER_PACKAGES),
                               "typelibs": " ".join(TYPELIBS),
                               "owner": f"{os.getuid()}:{os.getgid()}"}
    tool = container_tool()
    say(f"Compiling dbus-python and PyGObject in {BUILDER_IMAGE} ({tool}) ...")
    subprocess.run([tool, "run", "--rm", "-v", f"{appdir}:/python:ro,z", "-v", f"{out}:/out:z",
                    BUILDER_IMAGE, "bash", "-c", script], check=True)
    return out


# ---------------------------------------------------------------- the AppDir


def clean_env(**extra) -> dict:
    """The environment without what would make a Python look outside its own folders."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTHON", "PIP_", "VIRTUAL_ENV", "UV_", "CONDA"))}
    env.update(PYTHONNOUSERSITE="1", **extra)
    return env


def bundled_python(appdir: Path) -> Path:
    found = [p for p in sorted(appdir.glob("opt/python3*/bin/python3.*"))
             if not p.name.endswith("-config")]
    if not found:
        raise OSError(f"there is no Python in {appdir}")
    return found[0]


def make_appdir(appdir: Path) -> None:
    """Turn the AppDir of the Python into that of py-abbr."""
    python = bundled_python(appdir)
    parts = compiled_parts(appdir)
    say(f"Installing PyQt6, PyYAML, dbus-python and PyGObject into {python.relative_to(appdir)} ...")
    with tempfile.TemporaryDirectory() as tmp:
        reqs = Path(tmp) / "wheels.txt"
        reqs.write_text(requirements(WHEELS))
        pip = [str(python), "-s", "-m", "pip", "install", "--isolated", "--no-cache-dir",
               "--no-warn-script-location", "--disable-pip-version-check", "--quiet", "--no-deps"]
        subprocess.run([*pip, "--only-binary", ":all:", "--require-hashes", "-r", str(reqs)],
                       check=True, env=clean_env())
        subprocess.run([*pip, *map(str, sorted(parts.glob("wheels/*.whl")))], check=True,
                       env=clean_env())
    site = next(appdir.glob("opt/python3*/lib/python3.*/site-packages"))
    for pattern in PRUNE_GLOBS:
        for path in site.glob(pattern):
            shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    # libgirepository junto a _gi: su RUNPATH apunta a usr/lib de la AppDir
    lib = appdir / "usr" / "lib"
    shutil.copytree(parts / "lib", lib, dirs_exist_ok=True)
    for gi_so in (site / "gi").glob("_gi*.so"):
        rel = os.path.relpath(lib, gi_so.parent)
        set_runpath(gi_so, f"$ORIGIN/{rel}")
    # out with what makes it the Python's AppImage
    for pattern in ("AppRun", "*.desktop", "*.png", "*.svg", ".DirIcon", "usr/share/applications",
                    "usr/share/metainfo"):
        for path in appdir.glob(pattern):
            shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    share = appdir / "usr" / "share" / "py-abbr"
    for pattern in PROGRAM:
        for src in ROOT.glob(pattern):
            dest = share / src.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    apprun = appdir / "AppRun"
    apprun.write_text(APPRUN % {"python": python.relative_to(appdir)}, newline="\n")
    apprun.chmod(0o755)
    # the AppImage's own entry and icon (Exec is the AppImage itself)
    desktop = (ROOT / "packaging" / f"{APP_ID}.desktop").read_text()
    (appdir / f"{APP_ID}.desktop").write_text(desktop)
    shutil.copy2(ROOT / "packaging" / f"{APP_ID}.svg", appdir / f"{APP_ID}.svg")
    os.symlink(f"{APP_ID}.svg", appdir / ".DirIcon")
    icons = appdir / "usr" / "share" / "icons" / "hicolor" / "scalable" / "apps"
    icons.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "packaging" / f"{APP_ID}.svg", icons)


def set_runpath(path: Path, runpath: str) -> None:
    """Set the RUNPATH of a shared library with patchelf (on the host, or in the container)."""
    if shutil.which("patchelf"):
        subprocess.run(["patchelf", "--set-rpath", runpath, str(path)], check=True)
        return
    tool = container_tool()
    subprocess.run([tool, "run", "--rm", "-v", f"{path.parent}:/so:z", BUILDER_IMAGE, "bash", "-c",
                    "apt-get update -qq && apt-get install -y -qq patchelf >/dev/null && "
                    f"patchelf --set-rpath '{runpath}' /so/{path.name} && "
                    f"chown {os.getuid()}:{os.getgid()} /so/{path.name}"], check=True)


def check_imports(appdir: Path) -> None:
    """Stop if the bundled Python can't import what py-abbr needs, on its own."""
    code = ("import dbus, dbus.mainloop.glib, yaml; from gi.repository import GLib; "
            "from PyQt6 import QtCore, QtGui, QtWidgets, QtSvg; "
            "print(dbus.__version__, GLib.glib_version, QtCore.PYQT_VERSION_STR)")
    env = clean_env(QT_QPA_PLATFORM="offscreen",
                    GI_TYPELIB_PATH=str(appdir / "usr" / "lib" / "girepository-1.0"))
    r = subprocess.run([str(bundled_python(appdir)), "-s", "-c", code], capture_output=True,
                       text=True, env=env)
    if r.returncode != 0:
        raise OSError(f"the bundled Python cannot import what py-abbr needs:\n{r.stderr.strip()}")
    say(f"Bundled dbus-python, GLib (of the system), PyQt6: {r.stdout.strip()}")


def run_tests(appdir: Path) -> None:
    """The program's tests, with the AppImage's Python and libraries."""
    say("Running the tests with the AppImage's Python ...")
    env = clean_env(GI_TYPELIB_PATH=str(appdir / "usr" / "lib" / "girepository-1.0"))
    subprocess.run([str(bundled_python(appdir)), "-s", "tools/test.py"], cwd=ROOT, check=True,
                   env=env)


def smoke_test(appimage: Path) -> None:
    """Run the AppImage as a user with nothing installed would: an empty home folder."""
    with tempfile.TemporaryDirectory() as home:
        env = clean_env(HOME=home, APPIMAGE_EXTRACT_AND_RUN="1")
        for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
            env.pop(var, None)
        r = subprocess.run([str(appimage), "--expand", "ex", "isod"], capture_output=True, text=True,
                           env=env, cwd=home)
    if r.returncode != 0 or "isod:" not in r.stdout:
        raise OSError(f"the AppImage failed (--expand ex isod):\n{(r.stderr or r.stdout).strip()}")
    say(f"The AppImage runs on its own (empty home folder): {r.stdout.strip().splitlines()[0]}")


def open_to_all(appdir: Path) -> None:
    """Let everyone read the AppDir: folders 0755, files 0644, or 0755 if they can be run."""
    for folder, dirs, names in os.walk(appdir):
        for n in dirs + names:
            p = Path(folder, n)
            if not p.is_symlink():
                p.chmod(0o755 if p.is_dir() or p.stat().st_mode & stat.S_IXUSR else 0o644)
    appdir.chmod(0o755)


def bundle(output: Path, python: Path | None, appimagetool: Path | None, check: bool) -> Path:
    python = python or python_appimage(PYTHON)
    appimagetool = appimagetool or download(APPIMAGETOOL, cache_dir() / Path(APPIMAGETOOL).name)
    path = output / name(build_rpm.version())
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run([str(python.resolve()), "--appimage-extract"], cwd=tmp, check=True,
                       stdout=subprocess.DEVNULL)
        appdir = tmp / "squashfs-root"
        make_appdir(appdir)
        check_imports(appdir)
        if check:
            run_tests(appdir)
        open_to_all(appdir)
        # (sin FUSE, como en un contenedor, la herramienta corre extraída)
        env = dict(os.environ, ARCH=ARCH, APPIMAGE_EXTRACT_AND_RUN="1")
        tmp_out = path.with_name(path.name + ".tmp")
        subprocess.run([str(appimagetool.resolve()), "--no-appstream", "--comp", "zstd", str(appdir),
                        str(tmp_out)], check=True, env=env, stdout=subprocess.DEVNULL)
    os.replace(tmp_out, path)
    smoke_test(path)
    return path


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="tools/bundle-appimage.py",
                                 description="Make py-abbr's AppImage, with a Python of its own.")
    ap.add_argument("-o", "--output", type=Path,
                    help="the folder to write it in (default: build/release/)")
    ap.add_argument("--python", type=Path, metavar="APPIMAGE",
                    help="the Python AppImage to use (default: one of python-appimage, downloaded)")
    ap.add_argument("--appimagetool", type=Path, metavar="APPIMAGE",
                    help="the appimagetool to use (default: downloaded)")
    ap.add_argument("--no-check", action="store_true",
                    help="without running the tests with the AppImage's Python")
    args = ap.parse_args(argv)
    # absoluta: la prueba del final corre la AppImage desde otra carpeta
    output = (args.output or RELEASE).resolve()
    output.mkdir(parents=True, exist_ok=True)
    try:
        path = bundle(output, args.python, args.appimagetool, not args.no_check)
    except (OSError, subprocess.CalledProcessError, KeyError, StopIteration) as e:
        sys.exit(f"bundle-appimage.py: {e}")
    print(f"Wrote {path} ({path.stat().st_size / 1e6:.1f} MB).")


if __name__ == "__main__":
    main()
