#!/usr/bin/env python3
"""Gera os sprites do indicador direcional de inimigos (provisórios: a direção de arte virá depois).

    python3 docs/texturas/gerar_indicador.py

Escreve em assets/stealthcover/textures/gui/:
  stealth_arrow_calm.png     32x32  seta branca (mob perto, não percebeu o jogador)
  stealth_arrow_alert.png    32x32  a mesma seta, amarela (desconfiando)
  stealth_arrow_spotted.png  32x32  a mesma seta, vermelha (viu o jogador)
  stealth_ring.png           128x128 anel branco fino em volta da mira

As três setas têm a MESMA silhueta, porque o HUD sobrepõe uma à outra (o amarelo enche a branca da base à ponta).
A seta aponta para cima. Sem dependências: só a biblioteca padrão.
"""
import math
import struct
import sys
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "src/main/resources/assets/stealthcover/textures/gui"

SAMPLES = 4  # suavização: SAMPLES x SAMPLES amostras por pixel
OUTLINE = (20, 20, 20)
OUTLINE_WIDTH = 2.0
ARROW = [(16, 2), (29, 28), (16, 21), (3, 28)]
COLORS = {
    "calm": (235, 235, 235),
    "alert": (255, 210, 50),
    "spotted": (255, 50, 45),
}
RING_RADIUS = 62.0
RING_THICKNESS = 1.5


def inside(poly, x, y):
    """Ponto dentro do polígono (regra par-ímpar)."""
    hit = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def distance_to_edges(poly, x, y):
    best = float("inf")
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)))
    return best


def render(size, classify):
    """classify(x, y) -> (r, g, b) ou None; faz a média das amostras em cada pixel (alfa não pré-multiplicado)."""
    px = []
    total = SAMPLES * SAMPLES
    for py in range(size):
        row = []
        for pxl in range(size):
            r = g = b = hits = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    c = classify(pxl + (sx + 0.5) / SAMPLES, py + (sy + 0.5) / SAMPLES)
                    if c is not None:
                        r += c[0]
                        g += c[1]
                        b += c[2]
                        hits += 1
            row.append((r // hits, g // hits, b // hits, round(255 * hits / total)) if hits else (0, 0, 0, 0))
        px.append(row)
    return px


def arrow(color):
    def classify(x, y):
        if inside(ARROW, x, y):
            return color
        if distance_to_edges(ARROW, x, y) <= OUTLINE_WIDTH:
            return OUTLINE
        return None

    return render(32, classify)


def ring():
    half = RING_THICKNESS / 2

    def classify(x, y):
        d = math.hypot(x - 64, y - 64)
        return (255, 255, 255) if abs(d - RING_RADIUS) <= half else None

    return render(128, classify)


def write_png(path, px):
    height = len(px)
    width = len(px[0])
    raw = b"".join(b"\x00" + b"".join(bytes(p) for p in row) for row in px)

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, color in COLORS.items():
        write_png(OUT / f"stealth_arrow_{name}.png", arrow(color))
    write_png(OUT / "stealth_ring.png", ring())
    print("ok", OUT, file=sys.stderr)
