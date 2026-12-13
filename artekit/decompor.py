"""PNG -> ficha + paleta (o caminho inverso de `grade.compilar_ficha`).

Cada cor RGBA distinta vira um símbolo. As cores são agrupadas por alfa e ordenadas por
luminância em rampas de até 6 tons. Pixels com alfa 0 viram `.`; o RGB debaixo deles se
perde (é invisível), por isso a ida e volta compara com `Imagem.normalizada()`.
"""

import math
from pathlib import Path

from . import medidas
from .config import rgb_para_hex
from .png import Imagem

SIMBOLOS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
MAX_TONS = 6


class DecomporErro(ValueError):
    pass


def _dividir(tons):
    """Parte uma lista ordenada em ceil(n/6) rampas de tamanho quase igual."""
    k = math.ceil(len(tons) / MAX_TONS)
    base, extra = divmod(len(tons), k)
    saida, i = [], 0
    for j in range(k):
        n = base + (1 if j < extra else 0)
        saida.append(tons[i:i + n])
        i += n
    return saida


def montar(imagem, quadros=1):
    """-> (rampas, alfa, simbolo_de_cada_cor, grades). `quadros` empilhados na vertical."""
    if imagem.altura % quadros:
        raise DecomporErro(f"altura {imagem.altura} não divide em {quadros} quadros")
    cores = sorted({p for p in imagem.pixels if p[3] > 0},
                   key=lambda p: (p[3], medidas.luminancia(p), p[:3]))
    if len(cores) > len(SIMBOLOS):
        raise DecomporErro(f"{len(cores)} cores; o limite da ficha é {len(SIMBOLOS)} símbolos")
    por_alfa = {}
    for c in cores:
        por_alfa.setdefault(c[3], []).append(c)
    rampas, alfa, simbolo = {}, {}, {}
    ordem = 0
    for a in sorted(por_alfa, reverse=True):
        for grupo in _dividir(por_alfa[a]):
            nome = f"r{len(rampas) + 1}"
            rampas[nome] = [c[:3] for c in grupo]
            if a != 255:
                alfa[nome] = a
            for i, c in enumerate(grupo, 1):
                simbolo[c] = (SIMBOLOS[ordem], f"{nome}.{i}")
                ordem += 1
    alt = imagem.altura // quadros
    grades = []
    for q in range(quadros):
        linhas = []
        for y in range(q * alt, (q + 1) * alt):
            linhas.append("".join("." if p[3] == 0 else simbolo[p][0] for p in imagem.linha(y)))
        grades.append(linhas)
    return rampas, alfa, simbolo, grades


def texto_paleta(nome, resumo, rampas, alfa):
    out = [f'resumo = "{resumo}"', "", "[rampas]"]
    for r, tons in rampas.items():
        out.append(f"{r} = [" + ", ".join(f'"{rgb_para_hex(t)}"' for t in tons) + "]")
    if alfa:
        out += ["", "[alfa]"] + [f"{r} = {a}" for r, a in alfa.items()]
    return "\n".join(out) + "\n"


def texto_ficha(fid, perfil, familia, uso, simbolo, grades, frametime=None):
    out = [f'id = "{fid}"', f'perfil = "{perfil}"', f'familia = "{familia}"', f'uso = "{uso}"',
           'luz = "neutra"', "ancoras = []", ""]
    if frametime:
        out += ["[animacao]", f"frametime = {frametime}", ""]
    out.append("[simbolos]")
    for ch, ref in sorted({v for v in simbolo.values()}):
        out.append(f'{ch} = "{ref}"')
    for g in grades:
        out += ["", "[[quadro]]", 'grade = """'] + g + ['"""']
    return "\n".join(out) + "\n"


def decompor(imagem, fid, perfil, saida, quadros=1, frametime=1, familia=None, forcar=False):
    """Escreve `<saida>/fichas/<id>.toml` e `<saida>/paletas/<familia>.toml`; devolve os dois caminhos."""
    familia = familia or fid.replace("/", "_")
    rampas, alfa, simbolo, grades = montar(imagem, quadros)
    if not simbolo:
        raise DecomporErro("imagem totalmente transparente: nada a decompor")
    saida = Path(saida)
    f_ficha = saida / "fichas" / (fid + ".toml")
    f_paleta = saida / "paletas" / (familia + ".toml")
    for f in (f_ficha, f_paleta):
        if f.exists() and not forcar:
            raise DecomporErro(f"{f} já existe (use --forcar para sobrescrever)")
        f.parent.mkdir(parents=True, exist_ok=True)
    f_paleta.write_text(texto_paleta(familia, f"decomposta de {fid}", rampas, alfa), encoding="utf-8")
    f_ficha.write_text(texto_ficha(fid, perfil, familia, f"decomposta do PNG {fid}", simbolo, grades,
                                   frametime if quadros > 1 else None), encoding="utf-8")
    return f_ficha, f_paleta
