#!/usr/bin/env python3
"""Confere se o inventário de docs/texturas/README.md bate com os PNGs de assets/stealthcover/textures/.

    python3 docs/texturas/verificar.py

Falha (código 1) se existir PNG sem linha no inventário, linha sem PNG, ou tamanho diferente do declarado.
Lê só o cabeçalho IHDR dos PNGs, sem dependências.
"""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "src/main/resources/assets/stealthcover/textures"
README = Path(__file__).resolve().parent / "README.md"


def png_size(path):
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} não é PNG")
    return struct.unpack(">II", data[16:24])


def main():
    declared = {}
    for line in README.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*`([^`]+\.png)`\s*\|\s*(\d+)×(\d+)\s*\|", line)
        if m:
            declared[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    actual = {p.relative_to(TEXTURES).as_posix(): png_size(p) for p in sorted(TEXTURES.rglob("*.png"))}
    errors = []
    for name in sorted(actual.keys() - declared.keys()):
        errors.append(f"sem linha no inventário: {name}")
    for name in sorted(declared.keys() - actual.keys()):
        errors.append(f"inventário lista, mas o arquivo não existe: {name}")
    for name in sorted(actual.keys() & declared.keys()):
        if actual[name] != declared[name]:
            errors.append(f"tamanho diferente em {name}: arquivo {actual[name]}, inventário {declared[name]}")
    for e in errors:
        print(e, file=sys.stderr)
    print(f"{len(actual)} textura(s), {len(errors)} problema(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
