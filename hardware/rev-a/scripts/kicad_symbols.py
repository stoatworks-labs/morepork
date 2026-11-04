"""
Read-only access to KiCad's stock symbol libraries: the pins of a symbol, with
`extends` followed to the parent the pins actually live on.

Used by plan.py (so the capture plan never guesses a pin number) and by
check_schematic.py. Never writes anything: KiCad files change only through
Konnect or KiCad itself (AGENTS.md).
"""
import os
import re

KICAD_SYMBOLS = os.environ.get(
    "KICAD_SYMBOL_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols")

_cache = {}


def _block(text, name):
    m = re.search(r'^\t\(symbol "' + re.escape(name) + '"', text, re.M)
    if not m:
        return None
    start, depth, i = m.start() + 1, 0, m.start() + 1
    while True:
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1


def pins(lib_id):
    """{pin number: (name, electrical type)} for a stock symbol 'Lib:Name'."""
    if lib_id in _cache:
        return _cache[lib_id]
    lib, name = lib_id.split(":", 1)
    path = os.path.join(KICAD_SYMBOLS, lib + ".kicad_sym")
    text = open(path, encoding="utf-8").read()
    block = _block(text, name)
    if block is None:
        raise KeyError(f"{lib_id} is not in {path}")
    ext = re.search(r'\(extends "([^"]+)"\)', block)
    if ext:
        block = _block(text, ext.group(1))
    out = {}
    for m in re.finditer(r'\(pin (\w+) \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', block, re.S):
        out[m.group(3)] = (m.group(2), m.group(1))
    _cache[lib_id] = out
    return out
