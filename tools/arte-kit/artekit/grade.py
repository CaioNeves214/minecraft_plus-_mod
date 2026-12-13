"""Ficha -> pixels: grade, variantes, quadros animados, 16 direções e `.mcmeta`.

A textura é texto: cada símbolo da grade aponta para um tom de uma rampa da paleta, então
cor fora da paleta e pixel fora da grade não existem. `.` é sempre transparente.

Direções: o quadro `i` (0..15) é a peça girada `i * 22,5°` no sentido horário. Com forma
simétrica e luz neutra bastam 3 desenhos (0, 22,5 e 45°); os demais saem de espelho e giro
de 90°, que preservam a grade. Giro de 90° leva o quadro `i` ao quadro `i + 4`.
"""

import json
from dataclasses import dataclass

from .config import ConfigErro
from .png import Imagem

TRANSPARENTE = (0, 0, 0, 0)
N_DIRECOES = 16


@dataclass
class Saida:
    nome: str            # caminho relativo sem extensão, ex.: item/exemplo_dir03
    imagem: Imagem
    mcmeta: dict = None  # conteúdo do .png.mcmeta, quando animada


def rotacionar90(img):
    """Gira 90° no sentido horário (a grade é quadrada)."""
    n = img.largura
    if img.altura != n:
        raise ValueError("giro de 90° exige imagem quadrada")
    novo = [None] * (n * n)
    for y in range(n):
        for x in range(n):
            novo[x * n + (n - 1 - y)] = img.pixels[y * n + x]
    return Imagem(n, n, novo)


def espelhar(img):
    """Espelho horizontal."""
    pix = []
    for y in range(img.altura):
        pix.extend(reversed(img.linha(y)))
    return Imagem(img.largura, img.altura, pix)


def gerar_16(bases):
    """Três bases (0, 22,5, 45°) -> 16 quadros. Exige base 0 simétrica (quem chama valida)."""
    b0, b1, b2 = bases
    # Classes de i mod 4: 0 <- base 0; 1 <- base 1; 2 <- base 2; 3 <- espelho da base 1
    # (o quadro 15, que é -22,5°). Cada classe se completa por giros de 90° (+4 quadros).
    quadros = [None] * N_DIRECOES
    quadros[0], quadros[1], quadros[2], quadros[15] = b0, b1, b2, espelhar(b1)
    for inicio in (0, 1, 2, 15):
        q = quadros[inicio]
        for k in range(1, 4):
            q = rotacionar90(q)
            alvo = (inicio + 4 * k) % N_DIRECOES
            quadros[alvo] = q
    return quadros


def _pixels(quadro, resolver):
    pix = []
    for linha in quadro:
        for ch in linha:
            pix.append(TRANSPARENTE if ch == "." else resolver(ch))
    return Imagem(len(quadro[0]), len(quadro), pix)


def quadros_para_imagens(ficha, paleta, troca=None):
    """Imagens dos quadros da ficha, com os símbolos da variante aplicados por cima."""
    simbolos = dict(ficha.simbolos)
    if troca:
        simbolos.update(troca)
    cache = {}

    def resolver(ch):
        if ch not in cache:
            cache[ch] = paleta.cor(simbolos[ch])
        return cache[ch]

    try:
        return [_pixels(q, resolver) for q in ficha.quadros]
    except ConfigErro as e:
        raise ConfigErro(ficha.arquivo, e.campo, f"{e.motivo} (paleta '{paleta.nome}')") from e


def _simetrica(img):
    return espelhar(img).pixels == img.pixels


def _empilhar(imagens):
    pix = []
    for im in imagens:
        pix.extend(im.pixels)
    return Imagem(imagens[0].largura, sum(i.altura for i in imagens), pix)


def compilar_ficha(ficha, paleta):
    """Todas as saídas da ficha: base + variantes, cada uma com seus quadros/direções."""
    if ficha.familia != paleta.nome:
        raise ConfigErro(ficha.arquivo, "familia",
                         f"a ficha pede '{ficha.familia}', a paleta carregada é '{paleta.nome}'")
    conjuntos = [("", None)] + [(f"_{v.id}", v.simbolos) for v in ficha.variantes]
    saidas = []
    for sufixo, troca in conjuntos:
        imagens = quadros_para_imagens(ficha, paleta, troca)
        nome = ficha.id + sufixo
        if ficha.direcoes is not None:
            if len(imagens) == 3:
                if not _simetrica(imagens[0]):
                    raise ConfigErro(ficha.arquivo, "quadro[1]",
                                     "a base de 0° precisa ser simétrica (espelho horizontal); "
                                     "desenhe os 16 quadros")
                imagens = gerar_16(imagens)
            for i, im in enumerate(imagens):
                saidas.append(Saida(f"{nome}_dir{i:02d}", im))
        elif ficha.animacao is not None:
            meta = {"animation": {k: v for k, v in ficha.animacao.items()}}
            saidas.append(Saida(nome, _empilhar(imagens), meta))
        else:
            saidas.append(Saida(nome, imagens[0]))
    return saidas


def mcmeta_texto(meta):
    return json.dumps(meta, indent=2) + "\n"
