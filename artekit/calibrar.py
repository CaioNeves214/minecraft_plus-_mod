"""Mede os PNGs e os modelos 3D vanilla e escreve `vanilla.json` (as estatísticas, nunca a arte).

Entrada: o jar de recursos do Minecraft (zip com `assets/minecraft/textures/`). Imagens
totalmente transparentes são ignoradas. Percentis são nearest-rank (ver `medidas.py`).
"""

import json
import zipfile

from . import medidas, modelo3d
from .png import PngErro, ler_png

PREFIXO = "assets/minecraft/textures/"
CATEGORIAS = {
    "item": "item/",
    "block": "block/",
    "entity": "entity/",
    "gui_hud": "gui/sprites/hud/",
    "mob_effect": "mob_effect/",
}
PREFIXO_MODELOS = "assets/minecraft/models/"
METRICAS = ("cores", "orfaos", "contraste", "ocupacao", "luz", "travesseiro", "banding", "emenda")


def medir_categoria(zf, prefixo):
    """Lista de dicionários de `medidas.medir`, um por PNG não vazio; e a contagem de vazios."""
    medidas_ = []
    vazios = 0
    ignorados = []
    for nome in sorted(zf.namelist()):
        if not (nome.startswith(PREFIXO + prefixo) and nome.endswith(".png")):
            continue
        try:
            img = ler_png(zf.read(nome))
        except PngErro as e:
            ignorados.append(f"{nome}: {e}")
            continue
        if medidas.vazia(img):
            vazios += 1
            continue
        medidas_.append(medidas.medir(img))
    return medidas_, vazios, ignorados


def resumir(ms):
    if not ms:
        return {"n": 0}
    cores = [m["cores"] for m in ms]
    luz = [m["luz"] for m in ms if m["luz"] is not None]
    p = medidas.percentil
    return {
        "n": len(ms),
        "cores": {"p50": p(cores, .5), "p95": p(cores, .95), "p99": p(cores, .99)},
        "alfa_parcial": sum(1 for m in ms if m["alfa_parcial"]),
        "orfaos_p95": round(p([m["orfaos"] for m in ms], .95), 4),
        "contraste_p5": round(p([m["contraste"] for m in ms], .05), 1),
        "ocupacao": {"p5": round(p([m["ocupacao"] for m in ms], .05), 4),
                     "p95": round(p([m["ocupacao"] for m in ms], .95), 4)},
        "luz": {"mediana": round(p(luz, .5), 2), "p5": round(p(luz, .05), 2)},
        # amostras ordenadas: permitem calcular taxa de reprovação de uma regra sem o jar
        "amostras": {k: sorted(v for m in ms if (v := medidas.arredondar(m)[k]) is not None)
                     for k in METRICAS},
    }


def modelos_vanilla(zf):
    """{id: Modelo} dos modelos vanilla que trazem `elements` próprios."""
    brutos = {"minecraft:" + n[len(PREFIXO_MODELOS):-5]: json.loads(zf.read(n)) for n in sorted(zf.namelist())
              if n.startswith(PREFIXO_MODELOS) and n.endswith(".json")}
    return {i: modelo3d.de_json(d, brutos.get) for i, d in brutos.items() if "elements" in d}


def medir_modelos(zf):
    """Textura vanilla de bloco e item tem 16 px de lado, que é o padrão do leitor: não é preciso abri-las."""
    ms = [modelo3d.medir(m) for m in modelos_vanilla(zf).values()]
    if not ms:
        return {"n": 0}
    cubos = [m["cubos"] for m in ms]
    p = medidas.percentil
    return {"n": len(ms), "cubos": {"p50": p(cubos, .5), "p95": p(cubos, .95), "max": max(cubos)},
            "amostras": {k: sorted(round(m[k], 4) for m in ms) for k in ms[0]}}


def calibrar(jar):
    """Estatísticas por categoria do jar vanilla -> dicionário serializável."""
    with zipfile.ZipFile(jar) as zf:
        saida = {"fonte": "recursos vanilla (só estatísticas, nenhuma arte)", "categorias": {}}
        for nome, prefixo in CATEGORIAS.items():
            ms, vazios, ignorados = medir_categoria(zf, prefixo)
            resumo = resumir(ms)
            resumo["vazios_ignorados"] = vazios
            if ignorados:
                resumo["recusados"] = ignorados
            saida["categorias"][nome] = resumo
        saida["modelos"] = medir_modelos(zf)
    return saida


def escrever(dados, caminho):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=1, ensure_ascii=False)
        f.write("\n")


def tabela(dados):
    """Texto da tabela de resumo (sem as amostras)."""
    linhas = [f"{'categoria':<11}{'n':>6}  {'cores p50/p95/p99':<18}{'alfa parc.':>10}"
              f"{'órfãos p95':>12}{'contraste p5':>14}{'luz med/p5':>14}"]
    for nome, c in dados["categorias"].items():
        if not c["n"]:
            linhas.append(f"{nome:<11}{0:>6}  (sem imagens)")
            continue
        k = c["cores"]
        linhas.append(f"{nome:<11}{c['n']:>6}  {k['p50']}/{k['p95']}/{k['p99']:<10}"
                      f"{c['alfa_parcial']:>10}{c['orfaos_p95']:>12.2f}{c['contraste_p5']:>14.1f}"
                      f"{c['luz']['mediana']:>8.1f}/{c['luz']['p5']:<5.1f}")
    m = dados["modelos"]
    linhas.append(f"modelos 3D {m['n']:>6}  cubos p50/p95/máx {m['cubos']['p50']}/{m['cubos']['p95']}/{m['cubos']['max']}"
                  if m["n"] else "modelos 3D      0  (nenhum com elements)")
    return "\n".join(linhas)
