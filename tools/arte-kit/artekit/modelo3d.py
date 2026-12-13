"""Leitura e medidas de modelos 3D: `.bbmodel` (Blockbench) e JSON de modelo do Minecraft. Sem regras.

Os dois formatos viram o mesmo `Modelo`. Definições:
- tipo: "bloco" (bloco ou item: todo JSON e o formato `java_block` do Blockbench) ou "entidade" (o resto).
- densidade da face = `uv x (px da textura / uv_width) / tamanho do cubo`, por eixo, sem o inflate. 1 = um
  texel por unidade de modelo. Usa o tamanho REAL da textura: um PNG de 16 px num UV de 64 dá 0,25.
  Face de área zero não tem densidade. Textura desconhecida (`#all` de um molde) conta como 16 px.
- estiramento da face = maior desvio dos dois eixos, como razão >= 1 (0,5 e 2 valem 2).
- coplanares: duas faces de cubos diferentes, no mesmo plano e com a mesma normal, que se cobrem. É o que
  pisca no jogo (z-fighting). Mede a área comum, já com rotação, inflate e ossos.
- UV sobreposto: retângulos de UV de cubos diferentes que se cobrem na mesma textura.
"""

import base64
import json
import math
import struct
from dataclasses import dataclass, field

# eixo fixo de cada lado, se é a face do máximo, e os eixos medidos por (u, v)
LADOS = {"north": (2, 0, (0, 1)), "south": (2, 1, (0, 1)), "west": (0, 0, (2, 1)),
         "east": (0, 1, (2, 1)), "down": (1, 0, (0, 2)), "up": (1, 1, (0, 2))}
MALHAS = ("mesh", "texture_mesh", "spline", "billboard")
PX_PADRAO = 16
AREA_MIN = 0.01  # unidades²; abaixo disso é ruído de arredondamento
EPS = 1e-3


class ModeloErro(ValueError):
    """Arquivo de modelo ilegível."""


@dataclass
class Face:
    uv: tuple            # (u1, v1, u2, v2) em unidades de UV
    giro: int = 0        # rotação da textura, em graus
    textura: object = None
    escala: tuple = (1.0, 1.0)  # px da textura por unidade de UV


@dataclass
class Cubo:
    nome: str
    de: tuple
    ate: tuple
    faces: dict                    # lado -> Face
    inflate: float = 0.0
    angulos: tuple = (0, 0, 0)     # rotação do próprio cubo
    origem: tuple = (0, 0, 0)
    rescale: bool = False
    ossos: tuple = ()              # [(origem, ângulos)] do osso mais interno para a raiz

    def limites(self):
        """(mínimo, máximo) por eixo, com inflate e sem rotação."""
        return (tuple(min(a, b) - self.inflate for a, b in zip(self.de, self.ate)),
                tuple(max(a, b) + self.inflate for a, b in zip(self.de, self.ate)))

    def tamanho(self):
        return tuple(abs(b - a) for a, b in zip(self.de, self.ate))


@dataclass
class Modelo:
    tipo: str
    cubos: list = field(default_factory=list)
    ossos: list = field(default_factory=list)   # [(nome, nome do pai ou "")]
    malhas: list = field(default_factory=list)  # nomes do que não é cubo
    herdado: bool = False                       # os cubos vêm do `parent`


def _proteger(ler):
    """Conteúdo com forma inesperada vira `ModeloErro`, nunca um traceback."""
    def f(*args, **k):
        try:
            return ler(*args, **k)
        except ModeloErro:
            raise
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, struct.error) as e:
            raise ModeloErro(f"conteúdo inesperado ({type(e).__name__}: {e})") from e
    return f


def _vetor(v):
    x, y, z = v
    if not all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) for n in (x, y, z)):
        raise ModeloErro(f"coordenada inválida: {v}")
    return (x, y, z)


def ler_json(texto):
    try:
        d = json.loads(texto)
    except ValueError as e:
        raise ModeloErro(f"JSON inválido: {e}") from e
    if not isinstance(d, dict):
        raise ModeloErro("o modelo não é um objeto JSON")
    return d


def tamanho_png(dados):
    """(largura, altura) do cabeçalho, sem decodificar; None se não for PNG."""
    if dados[:8] != b"\x89PNG\r\n\x1a\n" or len(dados) < 24:
        return None
    return struct.unpack(">II", dados[16:24])


# ---------------------------------------------------------------- JSON do Minecraft

def id_modelo(texto):
    """'block/x' -> 'minecraft:block/x'."""
    return texto if ":" in texto else "minecraft:" + texto


def _resolver_textura(texturas, ref):
    for _ in range(16):  # `#a` -> `#b` -> ...; o limite corta ciclos
        if not isinstance(ref, str) or not ref.startswith("#"):
            return ref
        ref = texturas.get(ref[1:])
    return None


def _uv_padrao(lado, de, ate):
    """UV que o jogo deduz da posição quando a face não traz `uv`."""
    (x1, y1, z1), (x2, y2, z2) = de, ate
    return {"down": (x1, 16 - z2, x2, 16 - z1), "up": (x1, z1, x2, z2),
            "north": (16 - x2, 16 - y2, 16 - x1, 16 - y1), "south": (x1, 16 - y2, x2, 16 - y1),
            "west": (z1, 16 - y2, z2, 16 - y1), "east": (16 - z2, 16 - y2, 16 - z1, 16 - y1)}[lado]


@_proteger
def de_json(d, pai=lambda _id: None, tamanho=lambda _id: None):
    """`pai(id)` devolve o JSON do modelo pai ou None; `tamanho(id)`, o (w, h) de um quadro da textura ou None."""
    m = Modelo("bloco")
    if str(d.get("loader", "")).endswith(":obj"):
        m.malhas.append(f"{d['loader']} {d.get('model', '')}".strip())
    texturas, elementos, atual = {}, None, d
    for nivel in range(32):
        for k, v in atual.get("textures", {}).items():
            texturas.setdefault(k, v)
        if elementos is None and "elements" in atual:
            elementos, m.herdado = atual["elements"], nivel > 0
        atual = pai(id_modelo(atual["parent"])) if isinstance(atual.get("parent"), str) else None
        if atual is None:
            break
    for i, e in enumerate(elementos or []):
        de, ate, rot = _vetor(e["from"]), _vetor(e["to"]), e.get("rotation") or {}
        angulos = [0, 0, 0]
        if rot:
            angulos["xyz".index(rot["axis"])] = _vetor([rot["angle"]] * 3)[0]
        faces = {}
        for lado, f in e.get("faces", {}).items():
            tex = _resolver_textura(texturas, f.get("texture"))
            w, h = (tamanho(id_modelo(tex)) if isinstance(tex, str) else None) or (PX_PADRAO, PX_PADRAO)
            uv = tuple(f["uv"]) if "uv" in f else _uv_padrao(lado, de, ate)
            faces[lado] = Face(uv, f.get("rotation", 0), tex, (w / 16, h / 16))
        m.cubos.append(Cubo(str(e.get("name", f"elements[{i}]")), de, ate, faces, 0.0, tuple(angulos),
                            _vetor(rot.get("origin", (0, 0, 0))), bool(rot.get("rescale"))))
    return m


# ---------------------------------------------------------------- .bbmodel

def _textura_bb(t, resolucao, bloco):
    """Pixels por unidade de UV. O tamanho vem do PNG embutido; sem ele, dos campos width e height."""
    uvw, uvh = t.get("uv_width") or resolucao[0], t.get("uv_height") or resolucao[1]
    px, fonte = None, str(t.get("source", ""))
    if fonte.startswith("data:image/png;base64,"):
        try:
            px = tamanho_png(base64.b64decode(fonte.split(",", 1)[1][:64]))
        except ValueError:
            px = None
    w, h = px or (t.get("width") or uvw, t.get("height") or uvh)
    quadro = w * uvh / uvw
    if bloco and h > quadro and h % quadro == 0:
        h = quadro  # tira de animação: o UV cobre um quadro
    return (w / uvw, h / uvh)


def _uv_de_caixa(lado, canto, tam):
    """Retângulo do box UV clássico, para arquivo que não grava o UV das faces."""
    (u, v), (x, y, z) = canto, (math.floor(t) for t in tam)
    return {"east": (u, v + z, u + z, v + z + y), "north": (u + z, v + z, u + z + x, v + z + y),
            "west": (u + z + x, v + z, u + 2 * z + x, v + z + y),
            "south": (u + 2 * z + x, v + z, u + 2 * z + 2 * x, v + z + y),
            "up": (u + z, v, u + z + x, v + z), "down": (u + z + x, v, u + z + 2 * x, v + z)}[lado]


@_proteger
def de_bbmodel(d):
    formato = d["meta"].get("model_format", "free")
    m = Modelo("bloco" if formato == "java_block" else "entidade")
    res = d.get("resolution") or {}
    res = (res.get("width") or PX_PADRAO, res.get("height") or PX_PADRAO)
    texturas = {}
    for i, t in enumerate(d.get("textures", [])):
        texturas[i] = texturas[t.get("uuid")] = (i, _textura_bb(t, res, m.tipo == "bloco"))
    unica = texturas[0] if len(d.get("textures", [])) == 1 else (None, (1.0, 1.0))

    grupos = {g["uuid"]: g for g in d.get("groups", [])}  # formato 5: dados fora do outliner
    cadeia = {}

    def andar(nos, pai, acima):
        for no in nos:
            if isinstance(no, str):
                cadeia[no] = acima
                continue
            g = {**no, **grupos.get(no.get("uuid"), {})}
            nome = str(g.get("name", ""))
            m.ossos.append((nome, pai))
            # bloco não tem osso: no Blockbench o grupo só organiza, sem girar nada
            giro = () if m.tipo == "bloco" else ((_vetor(g.get("origin", (0, 0, 0))), _vetor(g.get("rotation", (0, 0, 0)))),)
            andar(no.get("children", []), nome, giro + acima)

    andar(d.get("outliner", []), "", ())
    for i, e in enumerate(d.get("elements", [])):
        nome, tipo = str(e.get("name", f"elements[{i}]")), e.get("type", "cube")
        if e.get("export") is False:
            continue
        if tipo in MALHAS:
            m.malhas.append(nome)
        if tipo != "cube":
            continue  # locator, câmera, caixa de colisão...
        de, ate = _vetor(e["from"]), _vetor(e["to"])
        tam, faces = tuple(abs(b - a) for a, b in zip(de, ate)), {}
        for lado, f in e.get("faces", {}).items():
            if "texture" in f and f["texture"] is None:
                continue  # face apagada
            uv = f.get("uv")
            if uv is None:
                uv = _uv_de_caixa(lado, e.get("uv_offset", (0, 0)), tam)
            tex, escala = texturas.get(f.get("texture"), unica) if f.get("texture") is not False else unica
            faces[lado] = Face(tuple(uv), f.get("rotation", 0), tex, escala)
        m.cubos.append(Cubo(nome, de, ate, faces, float(e.get("inflate", 0)), _vetor(e.get("rotation", (0, 0, 0))),
                            _vetor(e.get("origin", (0, 0, 0))), bool(e.get("rescale")), cadeia.get(e.get("uuid"), ())))
    if m.tipo == "bloco":
        m.ossos = []
    return m


# ---------------------------------------------------------------- densidade

def densidades(cubo):
    """[(lado, densidade em u, densidade em v, área da face)] das faces com área."""
    tam, out = cubo.tamanho(), []
    for lado, f in cubo.faces.items():
        a, b = (tam[i] for i in LADOS[lado][2])
        if a < EPS or b < EPS:
            continue
        u, v = abs(f.uv[2] - f.uv[0]) * f.escala[0], abs(f.uv[3] - f.uv[1]) * f.escala[1]
        if f.giro % 180:
            u, v = v, u
        out.append((lado, u / a, v / b, a * b))
    return out


def estiramento(du, dv):
    return max(max(d, 1 / d) if d > 0 else math.inf for d in (du, dv))


# ---------------------------------------------------------------- geometria

def _girar(p, origem, angulos):
    """Gira em x, depois y, depois z (a ordem do Blockbench e do jogo)."""
    x, y, z = (a - b for a, b in zip(p, origem))
    ax, ay, az = (math.radians(a) for a in angulos)
    y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
    x, z = x * math.cos(ay) + z * math.sin(ay), -x * math.sin(ay) + z * math.cos(ay)
    x, y = x * math.cos(az) - y * math.sin(az), x * math.sin(az) + y * math.cos(az)
    return (x + origem[0], y + origem[1], z + origem[2])


def _no_mundo(cubo, p):
    if cubo.rescale:
        eixo = next((i for i, a in enumerate(cubo.angulos) if a), None)
        if eixo is not None:
            k = 1 / math.cos(math.radians(cubo.angulos[eixo]))
            p = tuple(v if i == eixo else (v - o) * k + o for i, (v, o) in enumerate(zip(p, cubo.origem)))
    if any(cubo.angulos):
        p = _girar(p, cubo.origem, cubo.angulos)
    for origem, angulos in cubo.ossos:
        if any(angulos):
            p = _girar(p, origem, angulos)
    return p


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _ponto(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _faces_no_mundo(cubo):
    """[(lado, 4 cantos, normal para fora)] das faces com área."""
    de, ate = cubo.limites()
    centro = _no_mundo(cubo, tuple((a + b) / 2 for a, b in zip(de, ate)))
    out = []
    for lado in cubo.faces:
        fixo, maximo, (a, b) = LADOS[lado]
        if ate[a] - de[a] < EPS or ate[b] - de[b] < EPS:
            continue
        cantos = []
        for va, vb in ((de[a], de[b]), (ate[a], de[b]), (ate[a], ate[b]), (de[a], ate[b])):
            p = [0.0, 0.0, 0.0]
            p[fixo], p[a], p[b] = (ate if maximo else de)[fixo], va, vb
            cantos.append(_no_mundo(cubo, tuple(p)))
        fora = [0.0, 0.0, 0.0]
        fora[fixo] = 1.0 if maximo else -1.0
        meio = tuple((x + y) / 2 for x, y in zip(de, ate))
        normal = _sub(_no_mundo(cubo, tuple(m + f for m, f in zip(meio, fora))), centro)
        n = math.sqrt(_ponto(normal, normal))
        out.append((lado, cantos, tuple(v / n for v in normal)))
    return out


def _area_comum(a, b):
    """Área da interseção de dois retângulos do mesmo plano: recorta `b` pelos quatro lados de `a`."""
    e1, e2 = _sub(a[1], a[0]), _sub(a[3], a[0])
    l1, l2 = math.sqrt(_ponto(e1, e1)), math.sqrt(_ponto(e2, e2))
    poli = [(_ponto(_sub(p, a[0]), e1) / l1, _ponto(_sub(p, a[0]), e2) / l2) for p in b]
    for eixo, limite, sinal in ((0, 0, 1), (0, l1, -1), (1, 0, 1), (1, l2, -1)):
        novo = []
        for p, q in zip(poli, poli[1:] + poli[:1]):
            dp, dq = sinal * (p[eixo] - limite), sinal * (q[eixo] - limite)
            if dp >= 0:
                novo.append(p)
            if (dp >= 0) != (dq >= 0):
                t = dp / (dp - dq)
                novo.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        poli = novo
        if not poli:
            return 0.0
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poli, poli[1:] + poli[:1]))) / 2


def coplanares(cubos):
    """[(área, cubo a, lado a, cubo b, lado b)], da maior área para a menor."""
    faces = [(c, *f) for c in cubos for f in _faces_no_mundo(c)]
    out = []
    for i, (ca, la, pa, na) in enumerate(faces):
        for cb, lb, pb, nb in faces[i + 1:]:
            if ca is cb or _ponto(na, nb) < 1 - 1e-6 or abs(_ponto(na, _sub(pb[0], pa[0]))) > EPS:
                continue
            area = _area_comum(pa, pb)
            if area > AREA_MIN:
                out.append((area, ca, la, cb, lb))
    return sorted(out, key=lambda x: -x[0])


def _area_uv(a, b):
    def faixa(i):
        (a1, a2), (b1, b2) = sorted((a[i], a[i + 2])), sorted((b[i], b[i + 2]))
        return max(0.0, min(a2, b2) - max(a1, b1))
    return faixa(0) * faixa(1)


def uv_sobrepostos(cubos):
    """[(cubo a, lado a, cubo b, lado b)]: o primeiro par de faces de cada par de cubos."""
    out = []
    for i, a in enumerate(cubos):
        for b in cubos[i + 1:]:
            par = next(((a, la, b, lb) for la, fa in a.faces.items() for lb, fb in b.faces.items()
                        if fa.textura == fb.textura and _area_uv(fa.uv, fb.uv) > AREA_MIN), None)
            if par:
                out.append(par)
    return out


def medir(m):
    """As medidas que a calibração guarda de um modelo."""
    piores = [estiramento(du, dv) for c in m.cubos for _, du, dv, _ in densidades(c)]
    return {"cubos": len(m.cubos), "estiramento": max(piores, default=1.0),
            "coplanares": sum(x[0] for x in coplanares(m.cubos))}
