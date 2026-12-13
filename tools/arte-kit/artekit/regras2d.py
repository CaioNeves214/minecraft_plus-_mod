"""Regras 2D: P (pixels), R (paletas) e C (contrato do repositório). Cada uma devolve `Achado`s.

O `CATALOGO` é o de todas as regras; as M (modelos 3D) estão em `regras3d.py`.

Severidade: `B` bloqueia, `A` avisa. Regra estatística só bloqueia se reprovar no máximo 1% da
categoria vanilla equivalente (`conferir_severidades`). P01 e P03 são contrato do perfil e
ficam fora desse limite. Regra nova nasce `A`.
"""

import colorsys
import json
import math
import re
from dataclasses import dataclass, replace

from . import medidas
from .config import ConfigErro, rgb_para_hex

CATALOGO = {
    "C01": ("B", "PNG tem ficha ou entrada [[legado]] com SHA-256 igual"),
    "C02": ("B", "pixels do PNG iguais aos da ficha compilada"),
    "C03": ("B", "paleta, direção e configuração batem com a trava de aprovação"),
    "C04": ("B", "inventário bate com os arquivos"),
    "C05": ("B", "primeira peça da família aprovada pelo usuário"),
    "P01": ("B", "tamanho do perfil e nome válido"),
    "P02": ("B", "toda cor vem das rampas declaradas"),
    "P03": ("B", "alfa só 0 ou 255, salvo perfil translúcido"),
    "P04": ("B", "escala do [desenho] inteira e existente no Java"),
    "P05": ("B", "sem rotação livre"),
    "P06": ("B", "número de cores: acima do p99 bloqueia, acima do p95 avisa"),
    "P07": ("A", "pixels órfãos"),
    "P08": ("A", "contraste e ocupação"),
    "P09": ("A", "luz compatível com a declarada"),
    "P10": ("A", "sombreamento em travesseiro e banding"),
    "P11": ("A", "emenda do mosaico"),
    "P12": ("A", "silhueta repetida"),
    "P13": ("A", "peça destoa da família"),
    "R01": ("B", "rampa de 3 a 6 tons com luminância crescente"),
    "R02": ("A", "passos e matiz da rampa"),
    "R03": ("A", "famílias quase iguais"),
    "M01": ("B", "cubo de bloco ou item dentro de -16..32"),
    "M02": ("B", "rotação de bloco ou item em passos de 22,5, até 45, num eixo só"),
    "M03": ("B", "nomes e hierarquia de ossos"),
    "M04": ("B", "sem malha: só cubos e planos"),
    "M05": ("A", "densidade de 1 texel por unidade de modelo"),
    "M06": ("A", "faces coplanares, UV sobreposto e inflate sem motivo"),
    "M07": ("A", "número de cubos"),
}
ERRO = "ERRO"  # arquivo que nem dá para avaliar; sempre bloqueia

ESTATISTICAS = ("P06", "P07", "P08", "P09", "P10", "P11")
LIMITE_VANILLA = 0.01
RE_NOME_RECURSO = re.compile(r"^[a-z0-9_./-]+\.png$")  # o que o Minecraft aceita
IOU_MAX = 0.95
Z_MAX = 2.5
MIN_FAMILIA = 5
PASSO_MAX = 3.0
MATIZ_MIN = 3.0     # graus
SATURACAO_MIN = 0.1
DELTA_E_MIN = 5.0


@dataclass(frozen=True)
class Achado:
    regra: str
    severidade: str
    alvo: str      # id da ficha, 'paleta:x', 'textura:gui/x.png' ou 'projeto'
    local: str     # arquivo, com linha ou (x,y) quando houver
    medido: str
    esperado: str
    corrigir: str

    @property
    def bloqueia(self):
        return self.severidade == "B"

    def linha(self):
        return " | ".join((self.regra, self.local, self.medido, self.esperado, self.corrigir))


def achado(regra, alvo, local, medido, esperado, corrigir, severidade=None):
    sev = severidade or (CATALOGO[regra][0] if regra in CATALOGO else "B")
    return Achado(regra, sev, alvo, str(local), str(medido), str(esperado), corrigir)


def _n(v, casas=2):
    return f"{v:.{casas}f}".rstrip("0").rstrip(".") if casas else f"{v:.0f}"


# ---------------------------------------------------------------- limites do vanilla

class Limites:
    """Limites de um perfil, tirados das amostras do `vanilla.json`."""

    def __init__(self, perfil, vanilla):
        cat = vanilla.get("categorias", {}).get(perfil.categoria_vanilla)
        onde = f"categorias.{perfil.categoria_vanilla}"
        if not cat or not cat.get("n"):
            raise ConfigErro("vanilla.json", onde, f"sem amostras para o perfil '{perfil.nome}'")
        self.am = cat["amostras"]
        if "travesseiro" not in self.am:
            raise ConfigErro("vanilla.json", onde, "gerado por versão antiga; rode `arte.py calibrar`")
        p = medidas.percentil
        self.cores_a = p(self.am["cores"], .95)
        self.cores_b = perfil.max_cores or p(self.am["cores"], .99)
        self.orfaos = p(self.am["orfaos"], .95)
        self.contraste = p(self.am["contraste"], .05)
        self.ocupacao = (p(self.am["ocupacao"], .05), p(self.am["ocupacao"], .95))
        self.luz_min = p(self.am["luz"], .05)
        self.luz_neutra = p([abs(v) for v in self.am["luz"]], .5)
        self.travesseiro = p(self.am["travesseiro"], .95)
        self.banding = p(self.am["banding"], .95)
        self.emenda = p(self.am["emenda"], .95) if self.am["emenda"] else None

    def taxa(self, regra, severidade="A"):
        """Maior fração das amostras vanilla que a regra reprova nessa severidade."""
        def f(chave, ruim):
            v = self.am[chave]
            return sum(1 for x in v if ruim(x)) / len(v) if v else 0.0
        if regra == "P06":
            lim = self.cores_b if severidade == "B" else min(self.cores_a, self.cores_b)
            return f("cores", lambda x: x > lim)
        return {
            "P07": lambda: f("orfaos", lambda x: x > self.orfaos),
            "P08": lambda: sum((f("contraste", lambda x: x < self.contraste),
                                f("ocupacao", lambda x: not self.ocupacao[0] <= x <= self.ocupacao[1]))),
            "P09": lambda: max(f("luz", lambda x: x < self.luz_min),
                               f("luz", lambda x: abs(x) > self.luz_neutra)),
            "P10": lambda: sum((f("travesseiro", lambda x: x > self.travesseiro),
                                f("banding", lambda x: x > self.banding))),
            "P11": lambda: f("emenda", lambda x: self.emenda is not None and x > self.emenda),
        }[regra]()


def conferir_severidades(cfg, vanilla):
    """Recusa [severidade] inválida e regra de pixel bloqueante que reprove mais de 1% do vanilla."""
    for regra, sev in cfg.severidade.items():
        campo = f"severidade.{regra}"
        if regra not in CATALOGO:
            raise ConfigErro(cfg.arquivo, campo, "regra desconhecida")
        if sev not in ("A", "B"):
            raise ConfigErro(cfg.arquivo, campo, "use 'A' (avisa) ou 'B' (bloqueia)")
        if regra.startswith("C") and sev != "B":
            raise ConfigErro(cfg.arquivo, campo, "regra de contrato do repositório não pode virar aviso")
        if sev == "B" and regra in ("P12", "P13"):
            raise ConfigErro(cfg.arquivo, campo, "não há medida vanilla para ela; só pode avisar")
    if vanilla is None:
        return
    for perfil in cfg.perfis.values():
        lim = Limites(perfil, vanilla)
        for regra in ESTATISTICAS:
            if cfg.severidade.get(regra) == "B":
                taxa, campo = lim.taxa(regra), f"severidade.{regra}"
            elif regra == "P06" and cfg.severidade.get(regra) != "A":
                taxa, campo = lim.taxa("P06", "B"), f"perfis.{perfil.nome}.max_cores"
            else:
                continue
            if taxa > LIMITE_VANILLA:
                raise ConfigErro(cfg.arquivo, campo, f"reprovaria {taxa:.1%} do vanilla em "
                                 f"'{perfil.categoria_vanilla}'; bloquear exige no máximo 1%")


def aplicar_severidade(achados, cfg):
    return [replace(a, severidade=cfg.severidade[a.regra]) if a.regra in cfg.severidade else a
            for a in achados]


# ---------------------------------------------------------------- P: pixels de uma imagem

def _achar(img, ruim):
    """(contagem, 'x,y' do primeiro) dos pixels em que `ruim(pixel)`."""
    onde = [i for i, p in enumerate(img.pixels) if ruim(p)]
    return len(onde), (f"({onde[0] % img.largura},{onde[0] // img.largura})" if onde else "")


def p01_tamanho(alvo, local, largura, altura, perfil):
    if perfil.tamanho is None or (largura, altura) == perfil.tamanho:
        return []
    return [achado("P01", alvo, local, f"{largura}x{altura}", "%dx%d" % perfil.tamanho,
                   f"redesenhe no tamanho do perfil '{perfil.nome}'; não reescale")]


def p01_nome(alvo, rel):
    if RE_NOME_RECURSO.match(rel):
        return []
    return [achado("P01", alvo, rel, f"nome '{rel}'", "a-z, 0-9, _ . - e /",
                   "renomeie em minúsculas, sem espaço nem ':'")]


def p02_cores(alvo, local, img, paleta):
    # só a cor: transparência errada é assunto da P03
    rgb = {t for tons in paleta.rampas.values() for t in tons}
    n, xy = _achar(img, lambda p: p[3] > 0 and p[:3] not in rgb)
    if not n:
        return []
    x, y = map(int, xy[1:-1].split(","))
    return [achado("P02", alvo, f"{local} {xy}", f"{n} px fora da paleta, ex.: {rgb_para_hex(img.pixel(x, y))}",
                   f"tons das rampas de '{paleta.nome}'",
                   "use um tom existente; se faltar cor, pare e proponha a rampa ao usuário")]


def p03_alfa(alvo, local, img, perfil):
    if perfil.alfa_parcial:
        return []
    n, xy = _achar(img, lambda p: 0 < p[3] < 255)
    if not n:
        return []
    return [achado("P03", alvo, f"{local} {xy}", f"{n} px com alfa parcial", f"alfa 0 ou 255 no perfil '{perfil.nome}'",
                   "troque por tons opacos; sem suavização de borda")]


def regras_estatisticas(alvo, local, img, perfil, lim, luz=None, quadros=None):
    """P06 a P11 sobre uma imagem. `luz`: a declarada na ficha (None = não avaliar a P09)."""
    if medidas.vazia(img):
        return [achado(ERRO, alvo, local, "imagem toda transparente", "algum pixel opaco", "desenhe a peça")]
    m = medidas.arredondar(medidas.medir(img, quadros))
    cat = f"vanilla '{perfil.categoria_vanilla}'"
    out = []

    def add(regra, medido, esperado, corrigir, sev=None):
        out.append(achado(regra, alvo, local, medido, esperado, corrigir, sev))

    if m["cores"] > lim.cores_b:
        add("P06", f"{m['cores']} cores", f"até {lim.cores_b} ({cat})", "junte tons vizinhos da mesma rampa")
    elif m["cores"] > lim.cores_a:
        add("P06", f"{m['cores']} cores", f"até {lim.cores_a} (p95 {cat})", "junte tons vizinhos da mesma rampa", "A")
    if m["orfaos"] > lim.orfaos:
        add("P07", f"{m['orfaos']:.0%} de pixels órfãos", f"até {lim.orfaos:.0%} (p95 {cat})",
            "agrupe pixels soltos em manchas de 2 ou mais")
    if m["contraste"] < lim.contraste:
        add("P08", f"contraste {_n(m['contraste'], 1)}", f"pelo menos {_n(lim.contraste, 1)} (p5 {cat})",
            "afaste a sombra e a luz usando tons mais distantes da rampa")
    if not lim.ocupacao[0] <= m["ocupacao"] <= lim.ocupacao[1]:
        add("P08", f"ocupação {m['ocupacao']:.0%}",
            f"de {lim.ocupacao[0]:.0%} a {lim.ocupacao[1]:.0%} ({cat})", "ajuste o tamanho da silhueta no quadro")
    if luz == "topo-esquerda" and m["luz"] is not None and m["luz"] < lim.luz_min:
        add("P09", f"luz {_n(m['luz'], 1)} (inferior direita mais clara)", f"pelo menos {_n(lim.luz_min, 1)}",
            "passe os tons claros para cima e para a esquerda")
    if luz == "neutra" and m["luz"] is not None and abs(m["luz"]) > lim.luz_neutra:
        add("P09", f"luz {_n(m['luz'], 1)} na diagonal", f"entre -{_n(lim.luz_neutra, 1)} e {_n(lim.luz_neutra, 1)}",
            "distribua os tons por igual ou declare luz = \"topo-esquerda\"")
    if m["travesseiro"] > lim.travesseiro:
        add("P10", f"travesseiro {_n(m['travesseiro'])}", f"até {_n(lim.travesseiro)} (p95 {cat})",
            "não clareie da borda para o centro; ilumine por um lado só")
    if m["banding"] > lim.banding:
        add("P10", f"banding em {m['banding']:.0%} dos pixels", f"até {lim.banding:.0%} (p95 {cat})",
            "varie o comprimento das faixas de tom empilhadas")
    if perfil.categoria_vanilla == "block" and m["emenda"] is not None and lim.emenda is not None \
            and m["emenda"] > lim.emenda:
        add("P11", f"emenda {_n(m['emenda'])}x o maior degrau interno", f"até {_n(lim.emenda)} (p95 {cat})",
            "aproxime os tons das bordas opostas; confira o mosaico na prancha")
    return out


def juntar(achados):
    """Uma ficha com várias saídas repete o mesmo problema: fica o primeiro, com a contagem."""
    grupos = {}
    for a in achados:
        grupos.setdefault((a.regra, a.severidade, a.alvo, a.corrigir), []).append(a)
    return [replace(g[0], medido=f"{g[0].medido} (e mais {len(g) - 1} saídas)") if len(g) > 1 else g[0]
            for g in grupos.values()]


# ---------------------------------------------------------------- P: ficha

_NUMERO = re.compile(r"^([0-9]+\.?[0-9]*|\.[0-9]+)\s*[fFdDlL]?$")


def constante_java(texto, nome):
    """Valor textual de `<tipo> NOME = <valor>;` fora de comentários, e a linha; (None, 0) se não existe."""
    def apagar(m):  # mantém as quebras, para a linha continuar certa
        return m.group(0) if m.group(0)[0] in "\"'" else re.sub(r"[^\n]", " ", m.group(0))
    limpo = re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', apagar, texto, flags=re.S)
    m = re.search(r"\b(?:float|double|int|long|short|byte|Float|Double|Integer)\s+" + re.escape(nome)
                  + r"\s*=\s*([^;]+);", limpo)
    return (m.group(1).strip(), limpo.count("\n", 0, m.start()) + 1) if m else (None, 0)


def p04_p05_desenho(ficha, local, pasta_java):
    d = ficha.desenho
    if d is None:
        return []
    out = []
    if d.get("rotacao", "nenhuma") == "livre":
        out.append(achado("P05", ficha.id, f"{local} [desenho]", 'rotacao = "livre"', '"nenhuma" ou "quadros"',
                          "use [direcoes] com 16 quadros prontos e escolha o quadro no Java"))
    java, nome = d.get("java"), d.get("constante_escala")

    def p04(onde, medido, corrigir, esperado="inteiro >= 1"):
        out.append(achado("P04", ficha.id, onde, medido, esperado, corrigir))

    if not isinstance(java, str) or not isinstance(nome, str):
        p04(f"{local} [desenho]", "sem 'java' ou 'constante_escala'",
            "informe o arquivo Java e a constante que guarda a escala", "os dois campos")
        return out
    arq = pasta_java / java
    if not arq.is_file():
        p04(f"{local} [desenho]", f"{java} não existe", "corrija o caminho (base: caminhos.java do arte.toml)", "arquivo Java")
        return out
    valor, linha = constante_java(arq.read_text(encoding="utf-8"), nome)
    if valor is None:
        p04(java, f"constante {nome} não existe", f"declare {nome} = 1 e desenhe com ela")
        return out
    m = _NUMERO.match(valor)
    if not m:
        p04(f"{java}:{linha}", f"{nome} = {valor}", "use um número literal, para a escala poder ser conferida")
    elif float(m.group(1)) < 1 or float(m.group(1)) != int(float(m.group(1))):
        p04(f"{java}:{linha}", f"{nome} = {valor}", "use escala inteira e redesenhe a peça no tamanho certo")
    return out


def excecoes(ficha, local, achados, cfg):
    """Aplica as [[excecao]] da ficha: só perdoam aviso; em regra bloqueante, a exceção é erro."""
    perdoadas, out = set(), []
    for e in ficha.excecoes:
        r = e["regra"]
        if r not in CATALOGO:
            out.append(achado(ERRO, ficha.id, f"{local} [[excecao]]", f"regra '{r}'", "ID do catálogo", "corrija o ID"))
        elif cfg.severidade.get(r, CATALOGO[r][0]) == "B":
            out.append(achado(ERRO, ficha.id, f"{local} [[excecao]]", f"exceção para {r}, que bloqueia",
                              "exceção só de regra que avisa", "corrija a peça e apague a exceção"))
        else:
            perdoadas.add(r)
    return [a for a in achados if a.regra not in perdoadas] + out


# ---------------------------------------------------------------- P: peça contra as outras

def p12_silhueta(alvo, local, img, outras):
    """`outras`: lista de (nome, Imagem) da mesma categoria, sem as variantes da própria ficha."""
    a = medidas.silhueta(img)
    if len(a) == img.largura * img.altura:
        return []  # bloco cheio: a silhueta não diz nada
    pior = max(((medidas.iou(a, medidas.silhueta(o)), nome) for nome, o in outras
                if (o.largura, o.altura) == (img.largura, img.altura)), default=(0, ""))
    if pior[0] <= IOU_MAX:
        return []
    return [achado("P12", alvo, local, f"silhueta {pior[0]:.0%} igual à de {pior[1]}", f"até {IOU_MAX:.0%}",
                   "mude a forma, ou faça dela uma [[variante]]")]


def p13_familia(alvo, local, img, irmas):
    """`irmas`: imagens das outras fichas da família (a própria peça de fora, senão ela puxa a média)."""
    if len(irmas) < MIN_FAMILIA:
        return []
    out = []
    for nome, medir, piso in (("contraste", medidas.contraste, 5.0), ("luminância", medidas.luminancia_media, 5.0),
                              ("nº de cores", medidas.cores, 1.0)):
        vs = [medir(i) for i in irmas]
        media = sum(vs) / len(vs)
        desvio = max(math.sqrt(sum((v - media) ** 2 for v in vs) / len(vs)), piso)
        v = medir(img)
        z = (v - media) / desvio
        if abs(z) > Z_MAX:
            out.append(achado("P13", alvo, local, f"{nome} {_n(v, 1)} (z = {z:+.1f})",
                              f"perto de {_n(media, 1)}, a média da família",
                              f"aproxime {nome} das outras peças da família"))
    return out


# ---------------------------------------------------------------- R: paletas

def _matiz(rgb):
    h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return h * 360, s


def r01_r02_rampas(paleta, local):
    alvo, out = f"paleta:{paleta.nome}", []
    for nome, tons in paleta.rampas.items():
        onde = f"{local} rampas.{nome}"
        lum = [medidas.luminancia(t) for t in tons]
        if not 3 <= len(tons) <= 6:
            out.append(achado("R01", alvo, onde, f"nº de tons: {len(tons)}", "3 a 6 tons", "complete ou divida a rampa"))
        if any(b <= a for a, b in zip(lum, lum[1:])):
            i = next(i for i, (a, b) in enumerate(zip(lum, lum[1:]), 2) if b <= a)
            out.append(achado("R01", alvo, onde, f"tom {i} não é mais claro que o {i - 1}",
                              "luminância crescente", "ordene do escuro ao claro, sem repetir"))
            continue
        passos = [b - a for a, b in zip(lum, lum[1:])]
        if len(passos) >= 3:
            passos = passos[1:]  # o 1º tom costuma ser o contorno, bem mais escuro
        if len(passos) >= 2 and max(passos) / min(passos) > PASSO_MAX:
            out.append(achado("R02", alvo, onde, f"passo maior é {_n(max(passos) / min(passos), 1)}x o menor",
                              f"até {_n(PASSO_MAX)}x", "redistribua os tons do meio"))
        matizes = [h for h, s in map(_matiz, tons) if s >= SATURACAO_MIN]
        if len(matizes) >= 3:
            giro = max(min(abs(a - b), 360 - abs(a - b)) for a in matizes for b in matizes)
            if giro < MATIZ_MIN:
                out.append(achado("R02", alvo, onde, f"matiz varia {_n(giro, 1)} graus",
                                  f"pelo menos {_n(MATIZ_MIN)}", "esfrie a sombra ou aqueça a luz"))
    return out


def _lab(rgb):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    r, g, b = map(lin, rgb)
    x = f((.4124 * r + .3576 * g + .1805 * b) / .95047)
    y = f(.2126 * r + .7152 * g + .0722 * b)
    z = f((.0193 * r + .1192 * g + .9505 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def distancia_paletas(a, b):
    """Média, nos dois sentidos, da distância (CIE76) de cada tom ao mais próximo da outra paleta."""
    la, lb = ([_lab(t) for tons in p.rampas.values() for t in tons] for p in (a, b))
    ida = [min(math.dist(x, y) for y in lb) for x in la]
    volta = [min(math.dist(x, y) for y in la) for x in lb]
    return (sum(ida) + sum(volta)) / (len(ida) + len(volta))


def r03_parecidas(paletas, local_de):
    out = []
    for i, a in enumerate(paletas):
        for b in paletas[i + 1:]:
            if a.bioma and a.bioma == b.bioma:
                continue
            d = distancia_paletas(a, b)
            if d < DELTA_E_MIN:
                for x, y in ((a, b), (b, a)):
                    out.append(achado("R03", f"paleta:{x.nome}", local_de(x), f"distância {_n(d, 1)} de '{y.nome}'",
                                      f"pelo menos {_n(DELTA_E_MIN)}",
                                      "afaste as rampas, reuse a família, ou declare o mesmo `bioma` nas duas"))
    return out


# ---------------------------------------------------------------- C: arquivos publicados

def c02_publicado(alvo, rel, arquivo, saida, img):
    """O PNG publicado e o .mcmeta são exatamente o que a ficha compila."""
    out, esperada = [], saida.imagem.normalizada()
    real = img.normalizada()
    if (real.largura, real.altura) != (esperada.largura, esperada.altura):
        out.append(achado("C02", alvo, rel, f"{real.largura}x{real.altura}", f"{esperada.largura}x{esperada.altura}",
                          "não edite o PNG; corrija a ficha e rode `arte.py promover`"))
    else:
        difs = [i for i, (a, b) in enumerate(zip(real.pixels, esperada.pixels)) if a != b]
        if difs:
            xy = f"({difs[0] % real.largura},{difs[0] // real.largura})"
            out.append(achado("C02", alvo, f"{rel} {xy}", f"{len(difs)} px diferentes da ficha", "pixels iguais",
                              "não edite o PNG; corrija a ficha e rode `arte.py promover`"))
    meta = arquivo.with_name(arquivo.name + ".mcmeta")
    try:
        atual = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None
    except ValueError:
        atual = "ilegível"
    if atual != saida.mcmeta:
        out.append(achado("C02", alvo, f"{rel}.mcmeta", "animação diferente da ficha" if meta.exists() else "não existe",
                          "o .mcmeta gerado pela ficha" if saida.mcmeta else "nenhum .mcmeta",
                          "não edite o .mcmeta; corrija a ficha e rode `arte.py promover`"))
    return out


RE_LINHA = re.compile(r"^\|\s*`([^`]+\.png)`\s*\|\s*(\d+)×(\d+)\s*\|")
RE_FAIXA = re.compile(r"^(.+_dir)00\.\.15\.png$")


def ler_inventario(texto):
    """[(nº da linha, nome como escrito, [arquivos], (largura, altura))]. `x_dir00..15.png` vale os 16."""
    out = []
    for i, l in enumerate(texto.splitlines(), 1):
        m = RE_LINHA.match(l)
        if m:
            f = RE_FAIXA.match(m.group(1))
            nomes = [f"{f.group(1)}{k:02d}.png" for k in range(16)] if f else [m.group(1)]
            out.append((i, m.group(1), nomes, (int(m.group(2)), int(m.group(3)))))
    return out


def c04_inventario(rel_inventario, texto, publicados):
    """`publicados`: 'gui/x.png' -> (largura, altura)."""
    out, vistos = [], {}

    def add(nome, local, medido, esperado, corrigir):
        out.append(achado("C04", f"textura:{nome}", local, medido, esperado, corrigir))

    for n, escrito, nomes, tam in ler_inventario(texto or ""):
        local = f"{rel_inventario}:{n}"
        for nome in nomes:
            if nome in vistos:
                add(nome, local, f"'{escrito}' repetido (linha {vistos[nome]})", "uma linha por arquivo", "apague a repetida")
                continue
            vistos[nome] = n
            if nome not in publicados:
                add(nome, local, f"lista {nome}, que não existe", "só arquivos publicados", "apague a linha")
            elif publicados[nome] != tam:
                add(nome, local, "%d×%d" % tam, "%d×%d" % publicados[nome], "corrija o tamanho na linha")
    for nome in sorted(publicados.keys() - vistos.keys()):
        add(nome, rel_inventario, f"falta {nome}", "uma linha por arquivo",
            "acrescente a linha (o `arte.py promover` faz isso)")
    return out
