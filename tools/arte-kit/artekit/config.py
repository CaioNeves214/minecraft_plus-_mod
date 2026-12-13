"""Leitura de `arte.toml`, fichas e paletas (TOML via `tomllib`).

Todo erro vira `ConfigErro` com o arquivo e o campo: `arquivo: campo: o que está errado`.
"""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

LUZES = ("topo-esquerda", "neutra")
ROTACOES = ("nenhuma", "quadros", "livre")
RE_ID = re.compile(r"^[a-z0-9_]+(/[a-z0-9_]+)+$")
RE_NOME = re.compile(r"^[a-z0-9_]+$")
RE_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
RE_REF = re.compile(r"^([a-z0-9_]+)\.([1-9][0-9]*)$")


class ConfigErro(ValueError):
    """Arquivo de configuração, ficha ou paleta inválido."""

    def __init__(self, arquivo, campo, motivo):
        self.arquivo, self.campo, self.motivo = str(arquivo), campo, motivo
        super().__init__(f"{self.arquivo}: {campo}: {motivo}")


def carregar_toml(caminho):
    caminho = Path(caminho)
    try:
        with open(caminho, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError as e:
        raise ConfigErro(caminho, "(arquivo)", "não existe") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigErro(caminho, "(sintaxe TOML)", str(e)) from e


def _tipo(arq, campo, valor, tipo, nome):
    if isinstance(valor, bool) and tipo is not bool:
        raise ConfigErro(arq, campo, f"esperado {nome}")
    if not isinstance(valor, tipo):
        raise ConfigErro(arq, campo, f"esperado {nome}, veio {type(valor).__name__}")
    return valor


def _obrigatorio(arq, tabela, campo, tipo, nome):
    if campo not in tabela:
        raise ConfigErro(arq, campo, "campo obrigatório ausente")
    return _tipo(arq, campo, tabela[campo], tipo, nome)


# ---------------------------------------------------------------- paleta

@dataclass
class Paleta:
    nome: str
    resumo: str
    rampas: dict  # nome -> lista de (r, g, b), do escuro ao claro
    alfa: dict    # nome -> alfa 1..254 (só rampas translúcidas)
    arquivo: str = ""
    bioma: str = ""  # famílias do mesmo bioma podem ser parecidas (R03)

    def cor(self, ref):
        """'metal.3' -> (r, g, b, a). O tom é contado de 1, do mais escuro."""
        m = RE_REF.match(ref)
        if not m:
            raise ConfigErro(self.arquivo, f"símbolo '{ref}'", "use <rampa>.<tom>, ex.: metal.3")
        rampa, tom = m.group(1), int(m.group(2))
        if rampa not in self.rampas:
            raise ConfigErro(self.arquivo, f"símbolo '{ref}'", f"rampa '{rampa}' não existe")
        tons = self.rampas[rampa]
        if tom > len(tons):
            raise ConfigErro(self.arquivo, f"símbolo '{ref}'",
                             f"a rampa '{rampa}' tem {len(tons)} tons")
        r, g, b = tons[tom - 1]
        return (r, g, b, self.alfa.get(rampa, 255))


def hex_para_rgb(texto):
    return (int(texto[1:3], 16), int(texto[3:5], 16), int(texto[5:7], 16))


def rgb_para_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb[:3])


def carregar_paleta(caminho):
    caminho = Path(caminho)
    d = carregar_toml(caminho)
    arq = caminho.name
    rampas_brutas = _obrigatorio(arq, d, "rampas", dict, "tabela [rampas]")
    if not rampas_brutas:
        raise ConfigErro(arq, "rampas", "a paleta não tem nenhuma rampa")
    rampas = {}
    for nome, tons in rampas_brutas.items():
        if not RE_NOME.match(nome):
            raise ConfigErro(arq, f"rampas.{nome}", "nome só com a-z, 0-9 e _")
        _tipo(arq, f"rampas.{nome}", tons, list, "lista de cores")
        if not tons:
            raise ConfigErro(arq, f"rampas.{nome}", "rampa vazia")
        rampas[nome] = []
        for i, t in enumerate(tons, 1):
            if not isinstance(t, str) or not RE_HEX.match(t):
                raise ConfigErro(arq, f"rampas.{nome}[{i}]", f"'{t}' não é #rrggbb")
            rampas[nome].append(hex_para_rgb(t))
    alfa = {}
    for nome, a in _tipo(arq, "alfa", d.get("alfa", {}), dict, "tabela [alfa]").items():
        if nome not in rampas:
            raise ConfigErro(arq, f"alfa.{nome}", "não há rampa com esse nome")
        _tipo(arq, f"alfa.{nome}", a, int, "inteiro")
        if not 1 <= a <= 254:
            raise ConfigErro(arq, f"alfa.{nome}", "alfa translúcido vai de 1 a 254")
        alfa[nome] = a
    resumo = _tipo(arq, "resumo", d.get("resumo", ""), str, "texto")
    bioma = _tipo(arq, "bioma", d.get("bioma", ""), str, "texto")
    return Paleta(caminho.stem, resumo, rampas, alfa, arq, bioma)


# ---------------------------------------------------------------- ficha

@dataclass
class Variante:
    id: str
    simbolos: dict


@dataclass
class Ficha:
    id: str
    perfil: str
    familia: str
    uso: str
    luz: str
    ancoras: list
    simbolos: dict      # char -> 'rampa.tom'
    quadros: list       # cada quadro: lista de linhas (strings)
    desenho: dict = None
    animacao: dict = None
    variantes: list = field(default_factory=list)
    direcoes: dict = None
    excecoes: list = field(default_factory=list)
    arquivo: str = ""

    @property
    def largura(self):
        return len(self.quadros[0][0])

    @property
    def altura(self):
        return len(self.quadros[0])


def _grade(arq, campo, texto):
    linhas = [l.strip() for l in texto.strip().splitlines()]
    if not linhas or not all(linhas):
        raise ConfigErro(arq, campo, "grade vazia ou com linha em branco no meio")
    larg = len(linhas[0])
    for i, l in enumerate(linhas, 1):
        if len(l) != larg:
            raise ConfigErro(arq, f"{campo} linha {i}", f"tem {len(l)} símbolos, a primeira tem {larg}")
    return linhas


def _simbolos(arq, campo, tabela):
    saida = {}
    for ch, ref in _tipo(arq, campo, tabela, dict, "tabela de símbolos").items():
        if len(ch) != 1 or ch == "." or ch.isspace():
            raise ConfigErro(arq, f"{campo}.{ch}", "símbolo é 1 caractere visível e diferente de '.'")
        if not isinstance(ref, str) or not RE_REF.match(ref):
            raise ConfigErro(arq, f"{campo}.{ch}", f"'{ref}' não é <rampa>.<tom>")
        saida[ch] = ref
    return saida


def carregar_ficha(caminho):
    caminho = Path(caminho)
    d = carregar_toml(caminho)
    arq = caminho.name
    fid = _obrigatorio(arq, d, "id", str, "texto")
    if not RE_ID.match(fid):
        raise ConfigErro(arq, "id", f"'{fid}' deve ser categoria/nome em minúsculas (a-z, 0-9, _)")
    perfil = _obrigatorio(arq, d, "perfil", str, "texto")
    familia = _obrigatorio(arq, d, "familia", str, "texto")
    if not RE_NOME.match(familia):
        raise ConfigErro(arq, "familia", "nome só com a-z, 0-9 e _")
    uso = _obrigatorio(arq, d, "uso", str, "texto")
    luz = _obrigatorio(arq, d, "luz", str, "texto")
    if luz not in LUZES:
        raise ConfigErro(arq, "luz", f"'{luz}' não é um de {LUZES}")
    ancoras = _tipo(arq, "ancoras", d.get("ancoras", []), list, "lista de texto")
    simbolos = _simbolos(arq, "simbolos", d.get("simbolos", {}))

    brutos = _obrigatorio(arq, d, "quadro", list, "lista [[quadro]]")
    quadros = []
    for i, q in enumerate(brutos, 1):
        g = _grade(arq, f"quadro[{i}].grade", _obrigatorio(arq, q, "grade", str, "texto"))
        quadros.append(g)
    if not quadros:
        raise ConfigErro(arq, "quadro", "a ficha precisa de ao menos um [[quadro]]")
    dim = (len(quadros[0][0]), len(quadros[0]))
    for i, q in enumerate(quadros, 1):
        if (len(q[0]), len(q)) != dim:
            raise ConfigErro(arq, f"quadro[{i}]", f"mede {len(q[0])}x{len(q)}, o primeiro mede {dim[0]}x{dim[1]}")
    usados = {c for q in quadros for l in q for c in l} - {"."}
    faltam = usados - set(simbolos)
    if faltam:
        raise ConfigErro(arq, "quadro.grade", f"símbolos sem definição em [simbolos]: {''.join(sorted(faltam))}")

    desenho = d.get("desenho")
    if desenho is not None:
        _tipo(arq, "desenho", desenho, dict, "tabela [desenho]")
        rot = desenho.get("rotacao", "nenhuma")
        if rot not in ROTACOES:
            raise ConfigErro(arq, "desenho.rotacao", f"'{rot}' não é um de {ROTACOES}")

    animacao = d.get("animacao")
    if animacao is not None:
        _tipo(arq, "animacao", animacao, dict, "tabela [animacao]")
        ft = animacao.get("frametime", 1)
        if not isinstance(ft, int) or isinstance(ft, bool) or ft < 1:
            raise ConfigErro(arq, "animacao.frametime", "inteiro >= 1")

    variantes = []
    for i, v in enumerate(_tipo(arq, "variante", d.get("variante", []), list, "lista [[variante]]"), 1):
        vid = _obrigatorio(arq, v, "id", str, "texto")
        if not RE_NOME.match(vid):
            raise ConfigErro(arq, f"variante[{i}].id", "nome só com a-z, 0-9 e _")
        troca = _simbolos(arq, f"variante[{i}].simbolos", v.get("simbolos", {}))
        variantes.append(Variante(vid, troca))
    ids = [v.id for v in variantes]
    if len(set(ids)) != len(ids):
        raise ConfigErro(arq, "variante", "ids de variante repetidos")

    direcoes = d.get("direcoes")
    if direcoes is not None:
        _tipo(arq, "direcoes", direcoes, dict, "tabela [direcoes]")
        if direcoes.get("total", 16) != 16:
            raise ConfigErro(arq, "direcoes.total", "só 16 direções são suportadas")
        base = direcoes.get("base", [0, 22.5, 45])
        if [float(b) for b in base] != [0.0, 22.5, 45.0]:
            raise ConfigErro(arq, "direcoes.base", "a base é sempre [0, 22.5, 45]")
        if len(quadros) not in (3, 16):
            raise ConfigErro(arq, "quadro", f"com [direcoes] a ficha tem 3 quadros (base) ou 16, veio {len(quadros)}")
        if dim[0] != dim[1]:
            raise ConfigErro(arq, "quadro", "com [direcoes] a grade tem de ser quadrada")
        if animacao is not None:
            raise ConfigErro(arq, "animacao", "[animacao] e [direcoes] não combinam")
        if len(quadros) == 3 and luz != "neutra":
            raise ConfigErro(arq, "luz", "com luz direcional é preciso desenhar os 16 quadros")
    elif len(quadros) > 1 and animacao is None:
        raise ConfigErro(arq, "quadro", "vários quadros exigem [animacao] ou [direcoes]")

    excecoes = _excecoes(arq, d)
    return Ficha(fid, perfil, familia, uso, luz, ancoras, simbolos, quadros, desenho,
                 animacao, variantes, direcoes, excecoes, arq)


# ---------------------------------------------------------------- ficha de modelo 3D

@dataclass
class FichaModelo:
    """O `.toml` opcional ao lado do modelo: o que a geometria sozinha não diz."""
    id: str = ""
    ossos: str = ""                                       # contrato [ossos.*] do arte.toml, ou "livre"
    uv_compartilhado: list = field(default_factory=list)  # grupos de cubos que dividem o mesmo UV de propósito
    inflate: dict = field(default_factory=dict)           # cubo -> motivo do inflate
    excecoes: list = field(default_factory=list)


def _excecoes(arq, d):
    excecoes = _tipo(arq, "excecao", d.get("excecao", []), list, "lista [[excecao]]")
    for i, e in enumerate(excecoes, 1):
        _tipo(arq, f"excecao[{i}]", e, dict, "tabela [[excecao]]")
        _obrigatorio(arq, e, "regra", str, "texto")
        if not _obrigatorio(arq, e, "motivo", str, "texto").strip():
            raise ConfigErro(arq, f"excecao[{i}].motivo", "diga o motivo")
    return excecoes


def carregar_ficha_modelo(caminho, alvo):
    caminho = Path(caminho)
    d, arq = carregar_toml(caminho), caminho.name
    conhecidos = ("ossos", "uv_compartilhado", "inflate", "excecao")
    for k in d:
        if k not in conhecidos:
            raise ConfigErro(arq, k, f"campo desconhecido; use {conhecidos}")
    grupos = _tipo(arq, "uv_compartilhado", d.get("uv_compartilhado", []), list, "lista de grupos de cubos")
    for i, g in enumerate(grupos, 1):
        if not isinstance(g, list) or len(g) < 2 or not all(isinstance(n, str) for n in g):
            raise ConfigErro(arq, f"uv_compartilhado[{i}]", "esperado lista com 2 ou mais nomes de cubo")
    inflate = _tipo(arq, "inflate", d.get("inflate", {}), dict, "tabela [inflate]")
    for nome, motivo in inflate.items():
        if not _tipo(arq, f"inflate.{nome}", motivo, str, "texto").strip():
            raise ConfigErro(arq, f"inflate.{nome}", "diga o motivo")
    return FichaModelo(alvo, _tipo(arq, "ossos", d.get("ossos", ""), str, "texto"), grupos, inflate, _excecoes(arq, d))


# ---------------------------------------------------------------- arte.toml

@dataclass
class Perfil:
    nome: str
    tamanho: tuple          # (largura, altura) exigido; None = qualquer
    alfa_parcial: bool
    max_cores: int          # None = pela calibração
    categoria_vanilla: str  # chave em vanilla.json


@dataclass
class Config:
    raiz: Path
    modid: str
    caminhos: dict
    perfis: dict
    bruto: dict
    arquivo: str = ""
    origem: Path = None                               # o próprio arte.toml
    legado: dict = field(default_factory=dict)        # 'gui/x.png' -> sha256
    severidade: dict = field(default_factory=dict)    # regra -> 'A' ou 'B' (conferido em regras2d)
    gui_escalas: list = field(default_factory=lambda: [1, 2, 3, 4])
    modelos_ignorados: list = field(default_factory=list)  # caminhos ou padrões glob, relativos à raiz
    ossos: dict = field(default_factory=dict)         # contrato -> {osso: pai, "" na raiz}

    def caminho(self, chave):
        return self.raiz / self.caminhos[chave]


CAMINHOS_PADRAO = {
    "fichas": "arte/fichas",
    "paletas": "arte/paletas",
    "texturas": None,  # derivado do modid
    "modelos": "arte/modelos",  # fontes .bbmodel e a ficha opcional de cada modelo
    "modelos_json": None,       # derivado do modid: os JSONs que o jogo carrega
    "vanilla": "arte/vanilla.json",
    "saida": "build/arte",
    "direcao": "arte/DIRECAO.md",
    "lock": "arte/aprovados.lock",
    "inventario": "docs/texturas/README.md",
    "java": "src/main/java",  # base do campo [desenho].java das fichas
    "rascunho": "run/resourcepacks/arte-rascunho",
    "jar_vanilla": "build/moddev/artifacts/*client-extra*.jar",
}


def carregar_config(caminho):
    """Lê `arte.toml`. A raiz do mod é a pasta acima da pasta que contém o arquivo."""
    caminho = Path(caminho).resolve()
    d = carregar_toml(caminho)
    arq = caminho.name
    modid = _obrigatorio(arq, _tipo(arq, "mod", d.get("mod", {}), dict, "tabela [mod]"),
                         "id", str, "texto")
    caminhos = dict(CAMINHOS_PADRAO)
    caminhos["texturas"] = f"src/main/resources/assets/{modid}/textures"
    caminhos["modelos_json"] = f"src/main/resources/assets/{modid}/models"
    for k, v in _tipo(arq, "caminhos", d.get("caminhos", {}), dict, "tabela [caminhos]").items():
        if k not in caminhos:
            raise ConfigErro(arq, f"caminhos.{k}", f"chave desconhecida; use {sorted(caminhos)}")
        caminhos[k] = _tipo(arq, f"caminhos.{k}", v, str, "texto")
    perfis = {}
    for nome, p in _tipo(arq, "perfis", d.get("perfis", {}), dict, "tabela [perfis.*]").items():
        _tipo(arq, f"perfis.{nome}", p, dict, "tabela")
        tam = p.get("tamanho")
        if tam is not None:
            if (not isinstance(tam, list) or len(tam) != 2
                    or not all(isinstance(n, int) and n > 0 for n in tam)):
                raise ConfigErro(arq, f"perfis.{nome}.tamanho", "esperado [largura, altura]")
            tam = (tam[0], tam[1])
        mc = p.get("max_cores")
        if mc is not None and (not isinstance(mc, int) or mc < 1):
            raise ConfigErro(arq, f"perfis.{nome}.max_cores", "inteiro >= 1")
        perfis[nome] = Perfil(nome, tam, bool(p.get("alfa_parcial", False)), mc,
                              p.get("categoria_vanilla", nome))
    legado = {}
    for i, e in enumerate(_tipo(arq, "legado", d.get("legado", []), list, "lista [[legado]]"), 1):
        _tipo(arq, f"legado[{i}]", e, dict, "tabela [[legado]]")
        nome = _obrigatorio(arq, e, "arquivo", str, "texto")
        sha = _obrigatorio(arq, e, "sha256", str, "texto").lower()
        _obrigatorio(arq, e, "motivo", str, "texto")
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ConfigErro(arq, f"legado[{i}].sha256", "esperado SHA-256 em hexadecimal (64 dígitos)")
        if nome in legado:
            raise ConfigErro(arq, f"legado[{i}].arquivo", f"'{nome}' repetido")
        legado[nome] = sha
    severidade = _tipo(arq, "severidade", d.get("severidade", {}), dict, "tabela [severidade]")
    gui = _tipo(arq, "gui", d.get("gui", {}), dict, "tabela [gui]")
    escalas = _tipo(arq, "gui.escalas", gui.get("escalas", [1, 2, 3, 4]), list, "lista de inteiros")
    if not escalas or not all(isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 8 for n in escalas):
        raise ConfigErro(arq, "gui.escalas", "esperado inteiros de 1 a 8")
    modelos = _tipo(arq, "modelos", d.get("modelos", {}), dict, "tabela [modelos]")
    ignorar = _tipo(arq, "modelos.ignorar", modelos.get("ignorar", []), list, "lista de caminhos")
    if not all(isinstance(i, str) for i in ignorar):
        raise ConfigErro(arq, "modelos.ignorar", "esperado lista de textos")
    ossos = _tipo(arq, "ossos", d.get("ossos", {}), dict, "tabela [ossos.*]")
    for nome, contrato in ossos.items():
        _tipo(arq, f"ossos.{nome}", contrato, dict, "tabela osso = \"pai\"")
        if nome == "livre" or not contrato:
            raise ConfigErro(arq, f"ossos.{nome}", "'livre' é reservado" if contrato else "contrato sem nenhum osso")
        for osso, pai in contrato.items():
            if _tipo(arq, f"ossos.{nome}.{osso}", pai, str, "texto (\"\" = raiz)") and pai not in contrato:
                raise ConfigErro(arq, f"ossos.{nome}.{osso}", f"o pai '{pai}' não está no contrato")
    raiz = caminho.parent.parent
    return Config(raiz, modid, caminhos, perfis, d, arq, caminho, legado, severidade, escalas, ignorar, ossos)
