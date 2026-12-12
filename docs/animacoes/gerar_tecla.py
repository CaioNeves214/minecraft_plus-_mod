#!/usr/bin/env python3
"""Gera as texturas da tecla do indicador de cobertura (16x16, pixel art no estilo dos botões do Minecraft).

    python3 docs/animacoes/gerar_tecla.py

Escreve `key_v.png` (tecla com o V desenhado) e `key_blank.png` (tecla vazia, para quando o jogador troca a
tecla de cobertura: o jogo escreve o nome da tecla por cima) em assets/stealthcover/textures/gui/.
"""
import struct
import sys
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "src/main/resources/assets/stealthcover/textures/gui"

T = (0, 0, 0, 0)
BORDER = (0, 0, 0, 255)
HIGH = (255, 255, 255, 255)
FACE = (198, 198, 198, 255)
SHADE = (85, 85, 85, 255)
INK = (55, 55, 55, 255)

V_GLYPH = [
    "X.....X",
    "X.....X",
    ".X...X.",
    ".X...X.",
    "..X.X..",
    "..X.X..",
    "...X...",
]


def keycap(glyph):
    px = [[FACE] * 16 for _ in range(16)]
    for i in range(16):
        px[0][i] = px[15][i] = px[i][0] = px[i][15] = BORDER
    for i in (0, 15):  # rounded corners
        for j in (0, 15):
            px[i][j] = T
    for i in range(1, 15):
        px[1][i] = HIGH if i < 14 else px[1][i]
        px[i][1] = HIGH
    for i in range(2, 15):
        px[14][i] = SHADE
        px[i][14] = SHADE
    px[1][14] = FACE
    px[14][1] = FACE
    if glyph:
        for y, row in enumerate(glyph):
            for x, c in enumerate(row):
                if c == "X":
                    px[4 + y][4 + x] = INK
    return px


def write_png(path, px):
    raw = b"".join(b"\x00" + b"".join(bytes(p) for p in row) for row in px)

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    write_png(OUT / "key_v.png", keycap(V_GLYPH))
    write_png(OUT / "key_blank.png", keycap(None))
    print("ok", OUT, file=sys.stderr)
