"""Leitura e gravação de PNG em Python puro.

Lê os tipos de cor 0, 2, 3, 4 e 6 com 1, 2, 4 ou 8 bits; recusa entrelaçado e 16 bits.
Grava sempre RGBA de 8 bits. Uma imagem é `Imagem(largura, altura, pixels)`, com `pixels`
uma lista linha a linha de tuplas (r, g, b, a).
"""

import struct
import zlib
from dataclasses import dataclass

ASSINATURA = b"\x89PNG\r\n\x1a\n"
CANAIS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
PROFUNDIDADES = {0: (1, 2, 4, 8), 2: (8,), 3: (1, 2, 4, 8), 4: (8,), 6: (8,)}


class PngErro(ValueError):
    """PNG malformado ou fora do que o kit aceita."""


@dataclass
class Imagem:
    largura: int
    altura: int
    pixels: list  # largura * altura tuplas (r, g, b, a), linha a linha

    def pixel(self, x, y):
        return self.pixels[y * self.largura + x]

    def linha(self, y):
        return self.pixels[y * self.largura:(y + 1) * self.largura]

    def normalizada(self):
        """Pixels com alfa 0 viram (0, 0, 0, 0): o RGB debaixo de alfa 0 é invisível."""
        return Imagem(self.largura, self.altura,
                      [p if p[3] else (0, 0, 0, 0) for p in self.pixels])

    def recorte(self, y0, y1):
        return Imagem(self.largura, y1 - y0, self.pixels[y0 * self.largura:y1 * self.largura])


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _desfiltrar(dados, altura, bytes_linha, bpp):
    """Remove os filtros por linha; devolve uma lista de bytearray, um por linha."""
    linhas = []
    anterior = bytearray(bytes_linha)
    pos = 0
    for _ in range(altura):
        if pos + 1 + bytes_linha > len(dados):
            raise PngErro("dados de imagem truncados")
        filtro = dados[pos]
        atual = bytearray(dados[pos + 1:pos + 1 + bytes_linha])
        pos += 1 + bytes_linha
        if filtro == 0:
            pass
        elif filtro == 1:
            for i in range(bpp, bytes_linha):
                atual[i] = (atual[i] + atual[i - bpp]) & 255
        elif filtro == 2:
            for i in range(bytes_linha):
                atual[i] = (atual[i] + anterior[i]) & 255
        elif filtro == 3:
            for i in range(bytes_linha):
                esq = atual[i - bpp] if i >= bpp else 0
                atual[i] = (atual[i] + ((esq + anterior[i]) >> 1)) & 255
        elif filtro == 4:
            for i in range(bytes_linha):
                esq = atual[i - bpp] if i >= bpp else 0
                cima_esq = anterior[i - bpp] if i >= bpp else 0
                atual[i] = (atual[i] + _paeth(esq, anterior[i], cima_esq)) & 255
        else:
            raise PngErro(f"filtro PNG desconhecido: {filtro}")
        linhas.append(atual)
        anterior = atual
    return linhas


def _amostras(linha, largura, canais, prof):
    """Valores brutos de uma linha: largura * canais inteiros."""
    n = largura * canais
    if prof == 8:
        return linha[:n]
    por_byte = 8 // prof
    mascara = (1 << prof) - 1
    saida = []
    for byte in linha:
        for k in range(por_byte):
            saida.append((byte >> (8 - prof * (k + 1))) & mascara)
    return saida[:n]


def ler_png(dados):
    """Decodifica bytes PNG para `Imagem`. Levanta PngErro se não for suportado."""
    if dados[:8] != ASSINATURA:
        raise PngErro("não é PNG (assinatura inválida)")
    pos = 8
    ihdr = None
    plte = None
    trns = None
    idat = []
    while pos + 8 <= len(dados):
        tam, tipo = struct.unpack(">I4s", dados[pos:pos + 8])
        corpo = dados[pos + 8:pos + 8 + tam]
        pos += 12 + tam
        if tipo == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", corpo)
        elif tipo == b"PLTE":
            plte = corpo
        elif tipo == b"tRNS":
            trns = corpo
        elif tipo == b"IDAT":
            idat.append(corpo)
        elif tipo == b"IEND":
            break
    if ihdr is None or not idat:
        raise PngErro("PNG sem IHDR ou IDAT")
    largura, altura, prof, tipo_cor, compressao, filtragem, entrelacado = ihdr
    if entrelacado:
        raise PngErro("PNG entrelaçado não é suportado")
    if tipo_cor not in CANAIS or prof not in PROFUNDIDADES[tipo_cor]:
        raise PngErro(f"tipo de cor {tipo_cor} com {prof} bits não é suportado")
    canais = CANAIS[tipo_cor]
    bytes_linha = (largura * canais * prof + 7) // 8
    bpp = max(1, canais * prof // 8)
    try:
        bruto = zlib.decompress(b"".join(idat))
    except zlib.error as e:
        raise PngErro(f"zlib inválido: {e}") from e
    linhas = _desfiltrar(bruto, altura, bytes_linha, bpp)
    if tipo_cor == 3:
        if plte is None:
            raise PngErro("PNG indexado sem PLTE")
        pal = [(plte[i], plte[i + 1], plte[i + 2], 255) for i in range(0, len(plte) - 2, 3)]
        if trns:
            for i, a in enumerate(trns[:len(pal)]):
                pal[i] = pal[i][:3] + (a,)
    escala = 255 // ((1 << prof) - 1) if prof < 8 else 1
    chave = None
    if trns is not None and tipo_cor == 0:
        chave = struct.unpack(">H", trns[:2])[0]
    elif trns is not None and tipo_cor == 2:
        chave = struct.unpack(">HHH", trns[:6])
    pixels = []
    for linha in linhas:
        v = _amostras(linha, largura, canais, prof)
        if tipo_cor == 6:
            pixels.extend(zip(v[0::4], v[1::4], v[2::4], v[3::4]))
        elif tipo_cor == 2:
            for i in range(largura):
                r, g, b = v[3 * i], v[3 * i + 1], v[3 * i + 2]
                pixels.append((r, g, b, 0 if chave == (r, g, b) else 255))
        elif tipo_cor == 0:
            for c in v:
                g = c * escala
                pixels.append((g, g, g, 0 if chave == c else 255))
        elif tipo_cor == 4:
            pixels.extend((g, g, g, a) for g, a in zip(v[0::2], v[1::2]))
        else:
            try:
                pixels.extend(pal[i] for i in v)
            except IndexError as e:
                raise PngErro("índice fora da paleta") from e
    return Imagem(largura, altura, pixels)


def _bloco(tipo, corpo):
    crc = zlib.crc32(tipo + corpo) & 0xFFFFFFFF
    return struct.pack(">I", len(corpo)) + tipo + corpo + struct.pack(">I", crc)


def gravar_png(imagem):
    """Codifica `Imagem` como PNG RGBA de 8 bits (filtro 0, zlib nível 9)."""
    cru = bytearray()
    for y in range(imagem.altura):
        cru.append(0)
        for r, g, b, a in imagem.linha(y):
            cru += bytes((r, g, b, a))
    ihdr = struct.pack(">IIBBBBB", imagem.largura, imagem.altura, 8, 6, 0, 0, 0)
    return (ASSINATURA + _bloco(b"IHDR", ihdr) + _bloco(b"IDAT", zlib.compress(bytes(cru), 9))
            + _bloco(b"IEND", b""))
