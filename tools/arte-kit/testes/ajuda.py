"""Utilidades dos testes: codificador de PNG com qualquer tipo de cor e filtro, jar vanilla."""

import glob
import os
import struct
import zlib
from pathlib import Path


def bloco(tipo, corpo):
    return (struct.pack(">I", len(corpo)) + tipo + corpo
            + struct.pack(">I", zlib.crc32(tipo + corpo) & 0xFFFFFFFF))


def _filtrar(filtro, linha, anterior, bpp):
    out = bytearray()
    for i, v in enumerate(linha):
        a = linha[i - bpp] if i >= bpp else 0
        b = anterior[i]
        c = anterior[i - bpp] if i >= bpp else 0
        if filtro == 0:
            p = 0
        elif filtro == 1:
            p = a
        elif filtro == 2:
            p = b
        elif filtro == 3:
            p = (a + b) >> 1
        else:
            q = a + b - c
            pa, pb, pc = abs(q - a), abs(q - b), abs(q - c)
            p = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
        out.append((v - p) & 255)
    return out


def montar_png(largura, linhas, tipo_cor, prof, filtros=(0,), plte=None, trns=None, entrelacado=0):
    """`linhas`: lista de bytes já empacotados (formato bruto do PNG) por linha."""
    canais = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[tipo_cor]
    bpp = max(1, canais * prof // 8)
    cru = bytearray()
    anterior = bytes(len(linhas[0]))
    for i, l in enumerate(linhas):
        f = filtros[i % len(filtros)]
        cru.append(f)
        cru += _filtrar(f, l, anterior, bpp)
        anterior = l
    saida = b"\x89PNG\r\n\x1a\n"
    saida += bloco(b"IHDR", struct.pack(">IIBBBBB", largura, len(linhas), prof, tipo_cor, 0, 0, entrelacado))
    if plte:
        saida += bloco(b"PLTE", plte)
    if trns:
        saida += bloco(b"tRNS", trns)
    saida += bloco(b"IDAT", zlib.compress(bytes(cru)))
    return saida + bloco(b"IEND", b"")


def empacotar(valores, prof):
    """Empacota inteiros de `prof` bits (<8) em bytes, do bit mais alto para o mais baixo."""
    por = 8 // prof
    out = bytearray()
    for i in range(0, len(valores), por):
        b = 0
        grupo = valores[i:i + por]
        for k, v in enumerate(grupo):
            b |= v << (8 - prof * (k + 1))
        out.append(b)
    return bytes(out)


def jar_vanilla():
    """Caminho do jar de recursos vanilla, ou None (testes que o usam são pulados)."""
    env = os.environ.get("ARTE_VANILLA_JAR")
    if env and Path(env).exists():
        return env
    base = os.environ.get("ARTE_MOD_DIR")
    if base:
        achados = sorted(glob.glob(os.path.join(base, "build/moddev/artifacts/*client-extra*.jar")))
        if achados:
            return achados[-1]
    return None
