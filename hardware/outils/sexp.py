"""Lecteur minimal de fichiers KiCad (S-expressions) pour extraire les broches des symboles."""
from __future__ import annotations

import re
from pathlib import Path

_TOK = re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+)')


def parse(text: str):
    stack, cur = [], []
    for m in _TOK.finditer(text):
        t = m.group(1)
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return cur[0]


def _find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def symbols(path: str | Path) -> dict[str, list]:
    lib = parse(Path(path).read_text(encoding="utf-8"))
    return {s[1]: s for s in _find(lib, "symbol")}


def pins(lib: dict[str, list], name: str) -> list[tuple[str, str, str]]:
    """[(numéro, nom, type électrique)] d'un symbole, en suivant `extends`."""
    sym = lib[name]
    ext = _find(sym, "extends")
    if ext:
        return pins(lib, ext[0][1])
    out = []

    def walk(n):
        for c in n:
            if isinstance(c, list) and c:
                if c[0] == "pin":
                    nm = _find(c, "name")[0][1]
                    num = _find(c, "number")[0][1]
                    out.append((num, nm, c[1]))
                else:
                    walk(c)

    walk(sym)
    seen, res = set(), []
    for p in out:
        if p[0] not in seen:
            seen.add(p[0])
            res.append(p)
    return res
