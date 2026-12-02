#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Ayudante que mira el portapapeles de X11 y escribe cada cambio como una línea JSON.

Lo arranca py_abbr_clipboard.Watcher donde no sirve `wl-paste --watch`: en X11, y en
Wayland sin el protocolo «data control» (GNOME), donde se lee por XWayland, como hace
CopyQ (corre con QT_QPA_PLATFORM=xcb). Los argumentos dicen qué mirar: clipboard,
primary o los dos. No guarda nada: eso lo decide quien lo lee.
"""

import base64
import json
import sys

from py_abbr_clipboard import IMAGE_TYPES, SECRET_TYPE


def event_of(mime, source: str) -> dict:
    """The JSON event of mime (QMimeData) for source, as Watcher.handle reads it."""
    formats = list(mime.formats()) if mime is not None else []
    event = {"source": source, "state": "data" if formats else "nil", "types": formats,
             "secret": False}
    if not formats:
        return event
    if SECRET_TYPE in formats:
        event["secret"] = bytes(mime.data(SECRET_TYPE)).strip() != b"public"
        return event
    image = next((t for t in IMAGE_TYPES if t in formats), None)
    if image and not mime.hasText():
        event.update(image=base64.b64encode(bytes(mime.data(image))).decode(), mime=image)
    elif mime.hasText():
        event["text"] = mime.text()
    return event


def main(argv: list[str]) -> int:
    from py_abbr_qt.QtGui import QClipboard
    from py_abbr_qt.QtWidgets import QApplication

    sources = [a for a in argv if a in ("clipboard", "primary")] or ["clipboard"]
    app = QApplication(sys.argv[:1])
    clipboard = app.clipboard()
    modes = {"clipboard": QClipboard.Mode.Clipboard, "primary": QClipboard.Mode.Selection}

    def changed(mode):
        source = next((s for s, m in modes.items() if m == mode), None)
        if source in sources:
            print(json.dumps(event_of(clipboard.mimeData(mode), source)), flush=True)

    clipboard.changed.connect(changed)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
