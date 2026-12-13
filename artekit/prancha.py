"""Folhas de contato em PNG, para olho humano ou agente inspetor.

A prancha pode mostrar âncoras vanilla lidas do jar, por isso só é gravada na pasta de saída
(fora do git). Toda ampliação é inteira e por vizinho mais próximo.
"""

import glob
import json
import random
import zipfile

from . import medidas
from .estado import gravar_atomico, sha_saidas
from .config import ConfigErro
from .png import Imagem, gravar_png, ler_png

FUNDO = (58, 58, 64)
CLARO, ESCURO = (236, 236, 236), (24, 24, 28)
GRAMA = ((104, 150, 62), (92, 136, 54))
TINTA = (0, 0, 0)
MARGEM = 8
LEGENDA = ("linha 1: peça sobre fundo claro, escuro e grama; silhueta",
           "linha 2: tamanho real e escalas da GUI, sobre escuro e claro",
           "linha 3 (bloco): mosaico 3x3",
           "linha 3 ou 4 (se houver): demais saídas da ficha (variantes, direções, quadros)",
           "última linha (se houver): a peça e as âncoras vanilla, na mesma escala")


class Tela:
    def __init__(self, largura, altura, cor=FUNDO):
        self.w, self.h = largura, altura
        self.px = [cor] * (largura * altura)

    def retangulo(self, x, y, w, h, cor):
        """`cor`: um RGB, ou dois (xadrez de 8 px)."""
        for j in range(y, min(y + h, self.h)):
            for i in range(x, min(x + w, self.w)):
                self.px[j * self.w + i] = cor if isinstance(cor[0], int) else cor[((i - x) // 8 + (j - y) // 8) % 2]

    def colar(self, img, x, y, escala):
        for j in range(img.altura * escala):
            for i in range(img.largura * escala):
                r, g, b, a = img.pixels[j // escala * img.largura + i // escala]
                if a:
                    k = (y + j) * self.w + x + i
                    f = self.px[k]
                    self.px[k] = tuple((c * a + d * (255 - a) + 127) // 255 for c, d in zip((r, g, b), f))

    def imagem(self):
        return Imagem(self.w, self.h, [p + (255,) for p in self.px])


def escala_para(img):
    """8x até 32 px; peças maiores encolhem para a prancha caber na tela."""
    lado = max(img.largura, img.altura)
    return 8 if lado <= 32 else max(1, 256 // lado)


def pintar_silhueta(img):
    return Imagem(img.largura, img.altura, [TINTA + (255,) if p[3] else (0, 0, 0, 0) for p in img.pixels])


def mosaico(img, n=3):
    pix = []
    for _ in range(n):
        for y in range(img.altura):
            pix += img.linha(y) * n
    return Imagem(img.largura * n, img.altura * n, pix)


def montar(linhas):
    """`linhas`: listas de (imagem, escala, fundo). Empilha as linhas numa tela só."""
    larg = max(sum(i.largura * e + MARGEM for i, e, _ in l) for l in linhas) + MARGEM
    alt = sum(max(i.altura * e for i, e, _ in l) + MARGEM for l in linhas) + MARGEM
    tela, y = Tela(larg, alt), MARGEM
    for l in linhas:
        x = MARGEM
        for img, e, fundo in l:
            tela.retangulo(x, y, img.largura * e, img.altura * e, fundo)
            tela.colar(img, x, y, e)
            x += img.largura * e + MARGEM
        y += max(i.altura * e for i, e, _ in l) + MARGEM
    return tela.imagem()


def ler_ancora(zf, ancora):
    """'minecraft:item/iron_sword' -> Imagem (o 1º quadro, se for animada)."""
    modid, _, caminho = ancora.rpartition(":")
    nome = f"assets/{modid or 'minecraft'}/textures/{caminho}.png"
    try:
        img = ler_png(zf.read(nome))
    except KeyError as e:
        raise ConfigErro("ancoras", ancora, "não existe nos recursos vanilla") from e
    return medidas.quadros_quadrados(img)[0] if nome + ".mcmeta" in zf.namelist() else img


def achar_jar(cfg, jar=None):
    if jar:
        return jar
    achados = sorted(glob.glob(str(cfg.caminho("jar_vanilla"))))
    return achados[-1] if achados else None


def ler_ancoras(cfg, ficha, jar=None):
    jar = achar_jar(cfg, jar)
    if not ficha.ancoras or jar is None:
        return []
    with zipfile.ZipFile(jar) as zf:
        return [ler_ancora(zf, a) for a in ficha.ancoras]


def prancha(proj, peca, jar=None):
    """Grava a folha completa da peça; devolve o caminho."""
    img, e = peca.imagem, escala_para(peca.imagem)
    linhas = [[(img, e, CLARO), (img, e, ESCURO), (img, e, GRAMA), (pintar_silhueta(img), e, CLARO)],
              [(img, n, f) for f in (ESCURO, CLARO) for n in proj.cfg.gui_escalas]]
    if proj.cfg.perfis[peca.ficha.perfil].categoria_vanilla == "block":
        linhas.append([(mosaico(img), max(1, e // 2), ESCURO)])
    demais = [q for s in peca.saidas for q in peca.quadros(s)][1:]
    meia = max(1, e // 2)
    for i in range(0, len(demais), 8):
        linhas.append([(q, meia, ESCURO) for q in demais[i:i + 8]])
    ancoras = ler_ancoras(proj.cfg, peca.ficha, jar)
    if ancoras:
        linhas.append([(i, e, FUNDO) for i in [img] + ancoras])
    destino = proj.cfg.caminho("saida") / "pranchas" / (peca.id + ".png")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(gravar_png(montar(linhas)))
    return destino


def prancha_cega(proj, peca, jar=None, sorteio=None):
    """A peça entre 3 âncoras, em posição sorteada. Devolve (prancha, gabarito).

    O nome do arquivo e a saída do comando não revelam a posição: ela só está no gabarito.
    """
    sorteio = sorteio or random.SystemRandom()
    if len(peca.ficha.ancoras) < 3:
        raise ConfigErro(peca.local, "ancoras", "a prancha cega precisa de 3 âncoras vanilla")
    ancoras = ler_ancoras(proj.cfg, peca.ficha, jar)
    if not ancoras:
        raise ConfigErro(proj.cfg.arquivo, "caminhos.jar_vanilla", "jar de recursos vanilla não encontrado; passe --jar")
    itens = [(peca.id, peca.imagem)] + list(zip(peca.ficha.ancoras, ancoras))[:3]
    sorteio.shuffle(itens)
    nome = f"cega_{sha_saidas(peca.saidas)[:8]}"
    saida = proj.cfg.caminho("saida")
    folha = saida / "pranchas" / f"{nome}.png"
    folha.parent.mkdir(parents=True, exist_ok=True)
    e = min(escala_para(i) for _, i in itens)
    folha.write_bytes(gravar_png(montar([[(i, e, FUNDO) for _, i in itens]])))
    gabarito = saida / "gabaritos" / f"{nome}.json"
    ordem = [n for n, _ in itens]
    gravar_atomico(gabarito, json.dumps({"peca": peca.id, "posicao": ordem.index(peca.id) + 1, "ordem": ordem},
                                        ensure_ascii=False, indent=1) + "\n")
    return folha, gabarito
