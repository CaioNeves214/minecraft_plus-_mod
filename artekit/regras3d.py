"""Regras 3D (M): geometria, ossos, densidade e contagem de cubos. O catálogo é o de `regras2d`.

M01, M02 e M07 valem para bloco e item: são limites do formato do jogo, e só deles há medida vanilla (modelo
de entidade vive no código, não no jar). M03 e o UV sobreposto da M06 valem para entidade: em bloco, faces
repetirem o mesmo pedaço da textura é a regra. M04, M05 e o resto da M06 valem para todos.

Limites: M05 aceita até `ESTIRAMENTO_MAX`, a folga da cruz de planta vanilla (textura de 16 num plano de 14,4);
M06 (coplanares) e M07 usam o p95 das amostras `modelos` do `vanilla.json`.
"""

import re

from . import medidas
from . import modelo3d as m3
from .config import ConfigErro
from .regras2d import ERRO, LIMITE_VANILLA, _n, achado

LIVRE = "livre"
ESTIRAMENTO_MAX = 1.12
COORD = (-16, 32)
ANGULOS = (-45, -22.5, 0, 22.5, 45)
RE_OSSO = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
EPS = 1e-4


class Limites3D:
    """Limites tirados das amostras `modelos` do `vanilla.json`."""

    def __init__(self, vanilla):
        cat = (vanilla or {}).get("modelos", {})
        if not cat.get("n"):
            raise ConfigErro("vanilla.json", "modelos", "sem amostras de modelos 3D; rode `arte.py calibrar`")
        self.am = cat["amostras"]
        self.cubos = medidas.percentil(self.am["cubos"], .95)
        self.coplanares = medidas.percentil(self.am["coplanares"], .95)

    def taxa(self, regra):
        """Fração dos modelos vanilla que a regra reprova."""
        chave, lim = {"M05": ("estiramento", ESTIRAMENTO_MAX), "M06": ("coplanares", self.coplanares),
                      "M07": ("cubos", self.cubos)}[regra]
        return sum(1 for v in self.am[chave] if v > lim) / len(self.am[chave])


def conferir_severidades(cfg, vanilla):
    """Recusa `B` em M05, M06 ou M07 se a regra reprovar mais de 1% dos modelos vanilla."""
    if vanilla is None:
        return
    for regra in ("M05", "M06", "M07"):
        if cfg.severidade.get(regra) == "B":
            taxa = Limites3D(vanilla).taxa(regra)
            if taxa > LIMITE_VANILLA:
                raise ConfigErro(cfg.arquivo, f"severidade.{regra}", f"reprovaria {taxa:.1%} dos modelos vanilla; "
                                 "bloquear exige no máximo 1%")


# ---------------------------------------------------------------- M01 a M04: bloqueiam

def m01_limites(alvo, local, modelo):
    """Um achado por modelo, com o pior cubo: a correção costuma ser uma só."""
    fora = []
    for c in modelo.cubos:
        de, ate = c.limites()
        excesso = max(max(COORD[0] - v for v in de), max(v - COORD[1] for v in ate))
        if excesso > EPS:
            pior = min(de) if COORD[0] - min(de) >= max(ate) - COORD[1] else max(ate)
            fora.append((excesso, c.nome, pior))
    if not fora:
        return []
    _, nome, pior = max(fora)
    return [achado("M01", alvo, f"{local} [{nome}]", f"coordenada {_n(pior)} ({len(fora)} cubo(s) fora)",
                   f"de {COORD[0]} a {COORD[1]}", "reduza ou mova o cubo; o jogo recusa o modelo")]


def m02_rotacao(alvo, local, modelo):
    out = []
    for c in modelo.cubos:
        onde = f"{local} [{c.nome}]"
        ruim = next((a for a in c.angulos if not any(abs(a - ok) < EPS for ok in ANGULOS)), None)
        if ruim is not None:
            out.append(achado("M02", alvo, onde, f"ângulo {_n(ruim)}", "-45, -22.5, 0, 22.5 ou 45",
                              "use o ângulo permitido mais próximo"))
        elif sum(1 for a in c.angulos if abs(a) > EPS) > 1:
            out.append(achado("M02", alvo, onde, "rotação em mais de um eixo", "um eixo por cubo",
                              "gire em um eixo só, ou refaça a forma com dois cubos"))
    return out


def m03_ossos(alvo, local, modelo, contrato, contratos):
    """`contrato`: nome declarado na ficha do modelo ("" = nada); `contratos`: [ossos.*] do arte.toml."""
    out, nomes = [], [n for n, _ in modelo.ossos]

    def add(onde, medido, esperado, corrigir, sev=None):
        out.append(achado("M03", alvo, f"{local} {onde}".strip(), medido, esperado, corrigir, sev))

    for n in sorted(set(nomes)):
        if nomes.count(n) > 1:
            add(f"[{n}]", f"{nomes.count(n)} ossos com o mesmo nome", "nomes únicos", "renomeie os repetidos")
        if not RE_OSSO.match(n):
            add(f"[{n}]", f"osso '{n}'", "letras sem acento, dígitos e _", "renomeie: o código acha o osso pelo nome")
    if contrato == LIVRE:
        return out
    if not contrato:
        if contratos:
            add("", "sem contrato de ossos declarado", f"ossos = um de {sorted(contratos)} ou \"{LIVRE}\"",
                "declare `ossos` na ficha do modelo (.toml ao lado dele)", "A")
        return out
    if contrato not in contratos:
        add("", f"contrato '{contrato}' não existe", f"um de {sorted(contratos)} ou \"{LIVRE}\"",
            "corrija `ossos` na ficha do modelo")
        return out
    pais, esperados = dict(reversed(modelo.ossos)), contratos[contrato]
    sobra = sorted(set(nomes) - set(esperados))
    for osso, pai in esperados.items():
        if osso not in pais:
            add(f"[{osso}]", "osso ausente" + (f"; fora do contrato há: {', '.join(sobra)}" if sobra else ""),
                f"osso '{osso}' do contrato '{contrato}'", "crie o osso, ou renomeie o que faz o papel dele")
        elif pais[osso] != pai:
            add(f"[{osso}]", f"pai '{pais[osso]}'" if pais[osso] else "na raiz", f"pai '{pai}'" if pai else "na raiz",
                "mova o osso para o pai do contrato")
    return out


def m04_malha(alvo, local, modelo):
    if not modelo.malhas:
        return []
    return [achado("M04", alvo, f"{local} [{modelo.malhas[0]}]", f"{len(modelo.malhas)} malha(s)", "só cubos e planos",
                   "refaça com cubos, ou com planos de textura transparente")]


# ---------------------------------------------------------------- M05 a M07: avisam

def m05_densidade(alvo, local, modelo):
    todas = [(area, c.nome, lado, du, dv) for c in modelo.cubos for lado, du, dv, area in m3.densidades(c)]
    ruins = [t for t in todas if m3.estiramento(t[3], t[4]) > ESTIRAMENTO_MAX]
    if not ruins:
        return []
    _, nome, lado, du, dv = max(ruins, key=lambda t: t[0])  # a maior face: a pior costuma ser um UV degenerado
    return [achado("M05", alvo, f"{local} [{nome}.{lado}]",
                   f"densidade {_n(du)} x {_n(dv)} ({len(ruins)} de {len(todas)} faces fora)", "1 texel por unidade de modelo",
                   "ajuste o UV ao tamanho da face, ou o tamanho do UV do projeto ao da textura")]


def _pares(pares):
    a, la, b, lb = pares[0]
    return f"[{a.nome}.{la} e {b.nome}.{lb}]"


def m06_sobreposicao(alvo, local, modelo, ficha, lim):
    out = []
    planos = m3.coplanares(modelo.cubos)
    area = sum(p[0] for p in planos)
    if area > lim.coplanares:
        out.append(achado("M06", alvo, f"{local} {_pares([p[1:] for p in planos])}",
                          f"{len(planos)} par(es) de faces no mesmo plano, {_n(area)} unidades²", "nenhuma face coberta por outra",
                          "recue um dos cubos ou apague a face escondida; no jogo elas piscam"))
    if modelo.tipo != "entidade":
        return out
    juntos = [set(g) for g in ficha.uv_compartilhado]
    uv = [p for p in m3.uv_sobrepostos(modelo.cubos) if not any({p[0].nome, p[2].nome} <= g for g in juntos)]
    if uv:
        out.append(achado("M06", alvo, f"{local} {_pares(uv)}", f"{len(uv)} par(es) de cubos com UV sobreposto", "UV próprio por cubo",
                          "separe os UVs, ou declare `uv_compartilhado` na ficha do modelo"))
    inflados = [c for c in modelo.cubos if abs(c.inflate) > EPS and c.nome not in ficha.inflate]
    if inflados:
        out.append(achado("M06", alvo, f"{local} [{inflados[0].nome}]",
                          f"inflate {_n(inflados[0].inflate)} em {len(inflados)} cubo(s)", "inflate com motivo",
                          "zere o inflate, ou diga o motivo em [inflate] na ficha do modelo"))
    return out


def m07_cubos(alvo, local, modelo, lim):
    if len(modelo.cubos) <= lim.cubos:
        return []
    return [achado("M07", alvo, local, f"{len(modelo.cubos)} cubos", f"até {lim.cubos} (p95 dos modelos vanilla)",
                   "troque detalhes por pixels ou por planos com transparência")]


def regras_de_modelo(alvo, local, modelo, ficha, contratos, lim):
    """Todas as regras M. Cubos herdados do `parent` só passam pela M05: o resto se cobra no próprio pai."""
    out = m04_malha(alvo, local, modelo) + m05_densidade(alvo, local, modelo)
    if modelo.herdado:
        return out
    if modelo.tipo == "bloco":
        out += m01_limites(alvo, local, modelo) + m02_rotacao(alvo, local, modelo) + m07_cubos(alvo, local, modelo, lim)
    else:
        out += m03_ossos(alvo, local, modelo, ficha.ossos, contratos)
    return out + m06_sobreposicao(alvo, local, modelo, ficha, lim)


def ilegivel(alvo, local, erro):
    return achado(ERRO, alvo, local, str(erro), "modelo legível", "corrija o arquivo ou exporte de novo")
