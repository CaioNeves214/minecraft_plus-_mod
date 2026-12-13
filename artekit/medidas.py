"""Métricas puras sobre pixels. Sem E/S, sem regras: as regras (P##) usam estas medidas.

Definições (calibradas contra os PNGs vanilla do 1.21.1; ver `calibrar.py`):
- opaco: pixel com alfa > 0.
- cores: RGB distintos entre os opacos (o alfa não conta).
- alfa parcial: algum pixel com 0 < alfa < 255.
- órfão: pixel opaco cuja cor RGBA difere da de todos os vizinhos (8 vizinhos, dentro da
  imagem; vizinho transparente também difere). `fracao_orfaos` = órfãos / opacos.
- contraste: máximo - mínimo da luminância (Rec. 709, 0..255) entre os opacos.
- ocupação: opacos / total de pixels.
- luz diagonal: luminância média da metade superior esquerda menos a da inferior direita
  (corte pela anti-diagonal; a própria diagonal fica de fora). Positivo = luz de cima/esquerda.
- luminância média: média da luminância dos opacos.
- travesseiro: correlação de Pearson (-1..1) entre a luminância do opaco e a distância dele à
  borda da silhueta (fora da imagem conta como borda). Perto de 1 = clareia para o centro em
  todas as direções. 0 se houver menos de 3 distâncias ou cor única.
- banding: fração dos opacos em pilhas de 3 ou mais trechos paralelos (linhas ou colunas) de
  mesmo início e fim, com 3 ou mais pixels, cuja luminância só sobe ou só desce.
- emenda: maior degrau médio de luminância entre bordas opostas (a emenda do mosaico) dividido
  pelo maior degrau médio entre linhas/colunas vizinhas de dentro. Só em imagem toda opaca.
- IoU: interseção / união de duas silhuetas.
- tira vertical de quadros quadrados: travesseiro, banding e emenda são do pior quadro.
- percentil: posto mais próximo (nearest-rank), o que a calibração usa.
"""

import math

from .png import Imagem

VIZINHOS_8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def luminancia(p):
    return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]


def percentil(valores, p):
    """Nearest-rank: o menor valor tal que ao menos p dos dados ficam nele ou abaixo."""
    v = sorted(valores)
    if not v:
        raise ValueError("percentil de lista vazia")
    return v[max(0, math.ceil(p * len(v)) - 1)]


def opacos(img):
    return [p for p in img.pixels if p[3] > 0]


def vazia(img):
    return not any(p[3] > 0 for p in img.pixels)


def cores(img):
    return len({p[:3] for p in img.pixels if p[3] > 0})


def alfa_parcial(img):
    return any(0 < p[3] < 255 for p in img.pixels)


def contagem_orfaos(img):
    w, h, pix = img.largura, img.altura, img.pixels
    n = 0
    for y in range(h):
        for x in range(w):
            p = pix[y * w + x]
            if p[3] == 0:
                continue
            orfao = True
            for dx, dy in VIZINHOS_8:
                u, v = x + dx, y + dy
                if 0 <= u < w and 0 <= v < h and pix[v * w + u] == p:
                    orfao = False
                    break
            n += orfao
    return n


def fracao_orfaos(img):
    ops = sum(1 for p in img.pixels if p[3] > 0)
    return contagem_orfaos(img) / ops if ops else 0.0


def contraste(img):
    lum = [luminancia(p) for p in img.pixels if p[3] > 0]
    return max(lum) - min(lum) if lum else 0.0


def ocupacao(img):
    return sum(1 for p in img.pixels if p[3] > 0) / (img.largura * img.altura)


def luz_diagonal(img):
    """Diferença de luminância (superior esquerda - inferior direita); None se faltar metade."""
    w, h = img.largura, img.altura
    corte = (w + h - 2) / 2
    a, b = [], []
    for y in range(h):
        for x in range(w):
            p = img.pixels[y * w + x]
            if p[3] == 0:
                continue
            s = x + y
            if s < corte:
                a.append(luminancia(p))
            elif s > corte:
                b.append(luminancia(p))
    if not a or not b:
        return None
    return sum(a) / len(a) - sum(b) / len(b)


def luminancia_media(img):
    lum = [luminancia(p) for p in img.pixels if p[3] > 0]
    return sum(lum) / len(lum) if lum else 0.0


def distancias_borda(img):
    """Distância (em passos de 4 vizinhos) de cada pixel opaco à borda; 0 = transparente."""
    w, h = img.largura, img.altura
    dist = [0] * (w * h)
    frente = []
    for i, p in enumerate(img.pixels):
        if p[3] == 0:
            continue
        x, y = i % w, i // w
        dist[i] = -1
        if (x in (0, w - 1) or y in (0, h - 1) or img.pixels[i - 1][3] == 0 or img.pixels[i + 1][3] == 0
                or img.pixels[i - w][3] == 0 or img.pixels[i + w][3] == 0):
            frente.append(i)
    d = 1
    for i in frente:
        dist[i] = d
    while frente:
        d += 1
        prox = []
        for i in frente:
            x, y = i % w, i // w
            for j, dentro in ((i - 1, x > 0), (i + 1, x < w - 1), (i - w, y > 0), (i + w, y < h - 1)):
                if dentro and dist[j] == -1:
                    dist[j] = d
                    prox.append(j)
        frente = prox
    return dist


def travesseiro(img):
    pares = [(d, luminancia(p)) for d, p in zip(distancias_borda(img), img.pixels) if d]
    if len({d for d, _ in pares}) < 3:
        return 0.0
    n = len(pares)
    md = sum(d for d, _ in pares) / n
    ml = sum(v for _, v in pares) / n
    vd = sum((d - md) ** 2 for d, _ in pares)
    vl = sum((v - ml) ** 2 for _, v in pares)
    if vl < 1e-9:
        return 0.0
    return sum((d - md) * (v - ml) for d, v in pares) / math.sqrt(vd * vl)


def _trechos(linha, minimo=3):
    """{(início, fim): luminância} dos trechos de cor única com pelo menos `minimo` pixels."""
    saida, i = {}, 0
    while i < len(linha):
        j = i
        while j + 1 < len(linha) and linha[j + 1] == linha[i]:
            j += 1
        if linha[i][3] > 0 and j - i + 1 >= minimo:
            saida[(i, j)] = luminancia(linha[i])
        i = j + 1
    return saida


def banding(img):
    w, h = img.largura, img.altura
    marcados = set()
    for deitado in (True, False):
        if deitado:
            linhas = [_trechos(img.linha(y)) for y in range(h)]
        else:
            linhas = [_trechos(img.pixels[x::w]) for x in range(w)]
        for y, trechos in enumerate(linhas):
            for faixa, lum in trechos.items():
                for sinal in (1, -1):
                    pilha, v, k = 1, lum, y + 1
                    while k < len(linhas) and faixa in linhas[k] and (linhas[k][faixa] - v) * sinal > 0:
                        v = linhas[k][faixa]
                        pilha, k = pilha + 1, k + 1
                    if pilha >= 3:
                        for a in range(y, k):
                            for b in range(faixa[0], faixa[1] + 1):
                                marcados.add(a * w + b if deitado else b * w + a)
    ops = sum(1 for p in img.pixels if p[3] > 0)
    return len(marcados) / ops if ops else 0.0


def emenda(img):
    """None se a imagem não é toda opaca ou tem menos de 3 linhas ou colunas."""
    w, h = img.largura, img.altura
    if w < 3 or h < 3 or any(p[3] < 255 for p in img.pixels):
        return None
    lum = [luminancia(p) for p in img.pixels]
    pior = 0.0
    for linhas in ([lum[y * w:(y + 1) * w] for y in range(h)], [lum[x::w] for x in range(w)]):
        def degrau(a, b):
            return sum(abs(u - v) for u, v in zip(a, b)) / len(a)
        dentro = max(degrau(linhas[i], linhas[i + 1]) for i in range(len(linhas) - 1))
        pior = max(pior, degrau(linhas[-1], linhas[0]) / max(dentro, 1.0))
    return pior


def silhueta(img):
    return frozenset(i for i, p in enumerate(img.pixels) if p[3] > 0)


def iou(a, b):
    uniao = len(a | b)
    return len(a & b) / uniao if uniao else 0.0


def fatiar(img, altura):
    """Parte uma tira vertical em quadros de `altura` pixels."""
    w = img.largura
    return [Imagem(w, altura, img.pixels[y * w:(y + altura) * w]) for y in range(0, img.altura, altura)]


def quadros_quadrados(img):
    """Quadros de uma tira vertical vanilla (altura múltipla da largura); senão, a própria imagem."""
    if img.altura > img.largura and img.altura % img.largura == 0:
        return fatiar(img, img.largura)
    return [img]


CASAS = {"orfaos": 4, "contraste": 1, "ocupacao": 4, "luz": 2, "travesseiro": 3, "banding": 4, "emenda": 3}


def arredondar(m):
    """Mesmo arredondamento das amostras do vanilla.json, para comparar sem falso empate."""
    return {k: round(v, CASAS[k]) if k in CASAS and v is not None else v for k, v in m.items()}


def medir(img, quadros=None):
    """Todas as métricas de uma imagem não vazia. `quadros`: os da tira (padrão: quadrados)."""
    quadros = quadros or quadros_quadrados(img)
    emendas = [e for e in map(emenda, quadros) if e is not None]
    return {
        "cores": cores(img),
        "alfa_parcial": alfa_parcial(img),
        "orfaos": fracao_orfaos(img),
        "contraste": contraste(img),
        "ocupacao": ocupacao(img),
        "luz": luz_diagonal(img),
        "travesseiro": max(map(travesseiro, quadros)),
        "banding": max(map(banding, quadros)),
        "emenda": max(emendas) if emendas else None,
    }
