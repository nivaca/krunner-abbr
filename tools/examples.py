#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan
"""Trae las abreviaturas propuestas para los ejemplos y añade las elegidas.

    python3 tools/examples.py list
    python3 tools/examples.py show N
    python3 tools/examples.py add N [N…] [--replace]
    python3 tools/examples.py close N [N…] [--commit HASH]

Las propuestas llegan como incidencias de GitHub tituladas «Example: NOMBRE», que abre
«Suggest for the Examples…» del diálogo de configuración, con la abreviatura en un bloque
```toml. list las muestra con lo que conviene mirar (órdenes, nombres ya usados), show
enseña una entera, add la escribe al final de abbreviations.toml (sin confirmar nada en
git) y close cierra la incidencia con un agradecimiento, cuando ya está publicada. Usa la
orden gh, con la sesión de quien la corre.
"""

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "abbreviations.toml"
REPO = "nivaca/py-abbr"
SECTION = "# --- suggested for the examples"
TOML_BLOCK = re.compile(r"```toml\s*\n(.*?)```", re.S)
# lo que corre algo en el equipo de quien use los ejemplos: se mira con cuidado
RISKY = [
    (re.compile(r"\{cmd:"), "runs a command ({cmd:…}) on every key"),
    (re.compile(r"\bsh\("), "runs a command (the sh filter)"),
    (re.compile(r"\{env:"), "reads an environment variable"),
    (re.compile(r"\{file:"), "reads a file"),
    (re.compile(r"https?://"), "has a web address"),
]


def gh(*args: str) -> str:
    """Run gh and give its output; stop with its message if it fails."""
    res = subprocess.run(["gh", *args], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit(f"gh {' '.join(args[:2])}: {res.stderr.strip()}")
    return res.stdout


def issues(state: str = "open") -> list[dict]:
    """The issues of suggestions, the oldest first."""
    out = gh("issue", "list", "--repo", REPO, "--state", state, "--limit", "200",
             "--search", "Example: in:title", "--json", "number,title,body,author,url")
    found = [i for i in json.loads(out) if i["title"].startswith("Example:")]
    return sorted(found, key=lambda i: i["number"])


def issue(number: int) -> dict:
    return json.loads(gh("issue", "view", str(number), "--repo", REPO,
                         "--json", "number,title,body,author,url,state"))


def parse(body: str) -> tuple[dict, str]:
    """The abbreviations in the ```toml block of an issue, and an error ("" if none)."""
    m = TOML_BLOCK.search(body or "")
    if not m:
        return {}, "no ```toml block (perhaps too long for the address: pasted by hand?)"
    text = m.group(1)
    # una sola línea «clave = …» viene sin tabla: se le pone [abbr]
    if not re.search(r"(?m)^\s*\[", text):
        text = "[abbr]\n" + text
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return {}, f"not valid TOML: {e}"
    abbrs = data.get("abbr")
    if not isinstance(abbrs, dict) or not abbrs:
        return {}, "no [abbr] in it"
    other = sorted(set(data) - {"abbr"})
    if other:  # solo abreviaturas, nunca ajustes
        return {}, f"has other tables too: {', '.join(other)}"
    return abbrs, ""


def shipped() -> dict:
    return tomllib.loads(EXAMPLES.read_text()).get("abbr", {})


def warnings(key: str, value, existing: dict) -> list[str]:
    """What to look at before adding it."""
    out = []
    if key.lower() in {k.lower() for k in existing}:
        out.append("the name is already in the examples")
    fields = value if isinstance(value, dict) else {"text": value}
    flat = json.dumps(fields, ensure_ascii=False)
    out += [why for pattern, why in RISKY if pattern.search(flat)]
    if fields.get("action") == "run":
        out.append("Enter runs it as a command")
    if fields.get("ai"):
        out.append("sends text to Claude on Enter")
    return out


def toml_value(value) -> str:
    """A TOML value: strings and lists as JSON writes them (valid TOML), booleans, numbers."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return json.dumps(value, ensure_ascii=False)
    raise ValueError(f"unexpected value {value!r}")


def toml_key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key, ensure_ascii=False)


def table(key: str, value) -> str:
    """One abbreviation as an [abbr.NAME] table."""
    fields = value if isinstance(value, dict) else {"text": value}
    lines = [f"[abbr.{toml_key(key)}]"]
    lines += [f"{toml_key(k)} = {toml_value(v)}" for k, v in fields.items()]
    return "\n".join(lines) + "\n"


def describe(i: dict) -> None:
    abbrs, error = parse(i["body"])
    print(f"#{i['number']}  {i['title']}  ({i['author']['login']})  {i['url']}")
    if error:
        print(f"    ! {error}")
        return
    existing = shipped()
    for key, value in abbrs.items():
        fields = value if isinstance(value, dict) else {"text": value}
        print(f"    {key}: {fields.get('text') or fields.get('ai', '')!r}"
              + (f" — {fields['description']}" if fields.get("description") else ""))
        for w in warnings(key, value, existing):
            print(f"      ! {w}")


def cmd_list(args) -> None:
    found = issues("all" if args.all else "open")
    if not found:
        print("No suggestions.")
    for i in found:
        describe(i)
    # las propuestas hechas como pull request, si alguien las manda así
    prs = json.loads(gh("pr", "list", "--repo", REPO, "--json", "number,title,files,url"))
    for pr in prs:
        if any(f["path"] == "abbreviations.toml" for f in pr.get("files", [])):
            print(f"PR #{pr['number']}  {pr['title']}  {pr['url']}\n"
                  f"    gh pr checkout {pr['number']}  (then look, test, and merge it)")


def cmd_show(args) -> None:
    i = issue(args.number)
    print(i["body"])
    print("-" * 60)
    describe(i)


def cmd_add(args) -> None:
    text = EXAMPLES.read_text()
    existing = shipped()
    added = []
    for number in args.numbers:
        i = issue(number)
        abbrs, error = parse(i["body"])
        if error:
            sys.exit(f"#{number}: {error}")
        for key, value in abbrs.items():
            if key.lower() in {k.lower() for k in existing} and not args.replace:
                sys.exit(f"#{number}: “{key}” is already in the examples (--replace to put "
                         "this one instead)")
            if key in existing:  # --replace: quitar la anterior (en línea o en tabla)
                text = remove(text, key)
            block = f"# from #{number}, by {i['author']['login']}\n" + table(key, value)
            if SECTION not in text:
                text = text.rstrip("\n") + f"\n\n{SECTION}\n"
            text = text.rstrip("\n") + "\n\n" + block
            existing[key] = value
            added.append((number, key))
    tomllib.loads(text)  # que siga siendo TOML antes de escribirlo
    EXAMPLES.write_text(text)
    for number, key in added:
        print(f"Added “{key}” from #{number}.")
    print("Now: python3 tools/test.py, try it, and commit; then "
          f"python3 tools/examples.py close {' '.join(str(n) for n in args.numbers)} "
          "--commit HASH once it is pushed.")


def remove(text: str, key: str) -> str:
    """text without the abbreviation key (a line under [abbr], or its own table)."""
    k = re.escape(toml_key(key))
    text, n = re.subn(rf"(?m)^{k}\s*=.*\n", "", text, count=1)
    if n:
        return text
    return re.sub(rf"(?ms)^\[abbr\.{k}\]\n.*?(?=^\[|^# ---|\Z)", "", text, count=1)


def cmd_close(args) -> None:
    where = f" in {args.commit}" if args.commit else ""
    for number in args.numbers:
        gh("issue", "close", str(number), "--repo", REPO, "--comment",
           f"Thank you: it is in the examples now{where}.")
        print(f"Closed #{number}.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Suggested abbreviations for the examples.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list", help="the open suggestions, with what to look at")
    p.add_argument("--all", action="store_true", help="the closed ones too")
    p.set_defaults(run=cmd_list)
    p = sub.add_parser("show", help="one suggestion, whole")
    p.add_argument("number", type=int)
    p.set_defaults(run=cmd_show)
    p = sub.add_parser("add", help="write suggestions into abbreviations.toml")
    p.add_argument("numbers", type=int, nargs="+")
    p.add_argument("--replace", action="store_true", help="replace an example of the same name")
    p.set_defaults(run=cmd_add)
    p = sub.add_parser("close", help="close suggestions already published, with thanks")
    p.add_argument("numbers", type=int, nargs="+")
    p.add_argument("--commit", default="", help="the commit that added them")
    p.set_defaults(run=cmd_close)
    args = ap.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
