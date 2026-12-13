#!/usr/bin/env python3
"""Geometria do modelo do jogador para os geradores de poses e para `verificar_poses.py` (só biblioteca padrão).

As partes do modelo são independentes: girar o tronco não leva os braços nem a cabeça. `upper()` gira tronco, cabeça
e braços como UM grupo em torno do quadril e devolve a rotação e a posição de cada parte, prontas para o JSON. É o
que impede ombro solto do tronco: nunca posicione um braço à mão.

Eixos (os do JSON da PAL, em pixels do modelo e graus): +X = esquerda do jogador, +Y = cima, +Z = trás.
Rotações, vistas pelo jogador:
- X negativo leva a ponta do braço/perna para a frente; no tronco (e no grupo), X positivo inclina para a frente;
- Y negativo vira o grupo para a esquerda (e o braço estendido à frente também);
- Z positivo leva a ponta do braço/perna para a direita; no grupo, inclina para a ESQUERDA (saída `_outleft`).
A ordem é ZYX, a do `ModelPart` do jogo: primeiro X, depois Y, depois Z.
"""
import math

# Pivôs das partes com o modelo em pé.
PIVOT = {
    "head": (0, 24, 0), "torso": (0, 24, 0),
    "right_arm": (-5, 22, 0), "left_arm": (5, 22, 0),
    "right_leg": (-2, 12, 0), "left_leg": (2, 12, 0),
}
# Caixa de cada parte (mínimo, máximo) em relação ao pivô; braços da skin clássica, os mais largos.
BOX = {
    "head": ((-4, 0, -4), (4, 8, 4)), "torso": ((-4, -12, -2), (4, 0, 2)),
    "right_arm": ((-3, -10, -2), (1, 2, 2)), "left_arm": ((-1, -10, -2), (3, 2, 2)),
    "right_leg": ((-2, -12, -2), (2, 0, 2)), "left_leg": ((-2, -12, -2), (2, 0, 2)),
}
HIP = (0, 12, 0)
LEG = 12
# Pixels do modelo em um bloco (o jogo desenha o jogador a 0,9375 da escala de 16 px por bloco).
PX_PER_BLOCK = 16 / 0.9375


def add(a, b):
    return tuple(p + q for p, q in zip(a, b))


def subtract(a, b):
    return tuple(p - q for p, q in zip(a, b))


def matrix(rotation):
    """Matriz 3x3 (nos eixos do JSON) de uma rotação [x, y, z] em graus."""
    x, y, z = (math.radians(v) for v in rotation)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    # Rz * Ry * Rx no espaço do ModelPart, que tem o Y para baixo.
    m = ((cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
         (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
         (-sy, cy * sx, cy * cx))
    flip = (1, -1, 1)
    return tuple(tuple(flip[i] * m[i][j] * flip[j] for j in range(3)) for i in range(3))


def apply(m, v):
    return tuple(sum(m[i][j] * v[j] for j in range(3)) for i in range(3))


def rotate(rotation, v):
    return apply(matrix(rotation), v)


def compose(outer, inner):
    """A rotação [x, y, z] equivalente a `inner` seguida de `outer` (braço com rotação própria dentro do grupo)."""
    a, b = matrix(outer), matrix(inner)
    m = [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    flip = (1, -1, 1)
    m = [[flip[i] * m[i][j] * flip[j] for j in range(3)] for i in range(3)]
    y = math.asin(max(-1.0, min(1.0, -m[2][0])))
    if abs(m[2][0]) < 1 - 1e-9:
        x, z = math.atan2(m[2][1], m[2][2]), math.atan2(m[1][0], m[0][0])
    else:  # Y a 90 graus: X e Z giram no mesmo eixo, tudo fica no X
        x, z = math.atan2(-m[1][2], m[1][1]), 0.0
    return [math.degrees(v) for v in (x, y, z)]


def upper(lean=(0, 0, 0), hip=(0, 0, 0), right_arm=(0, 0, 0), left_arm=(0, 0, 0), head_sink=0.0):
    """Tronco, cabeça e braços girados juntos em torno do quadril.

    lean       rotação do grupo [x, y, z] (ver os sinais no topo do arquivo)
    hip        deslocamento do quadril em px, e com ele o grupo todo (ex.: (0, -2, 0) = 2 px mais baixo)
    right_arm, left_arm  rotação própria de cada braço, em relação ao tronco
    head_sink  quanto a cabeça afunda no pescoço (px); ela só recebe posição, porque a rotação segue a câmera

    Devolve {parte: {"rotation": [...], "position": [...]}} (a cabeça sem "rotation").
    """
    def moved(part):
        arm = subtract(PIVOT[part], HIP)
        return add(hip, subtract(rotate(lean, arm), arm))

    neck = moved("head")
    parts = {
        "torso": {"rotation": list(lean), "position": list(moved("torso"))},
        "head": {"position": [neck[0], neck[1] - head_sink, neck[2]]},
    }
    for part, own in (("right_arm", right_arm), ("left_arm", left_arm)):
        parts[part] = {"rotation": compose(lean, own), "position": list(moved(part))}
    return {part: {channel: rounded(v) for channel, v in channels.items()} for part, channels in parts.items()}


def turn_upper(parts, extra, pivot):
    """Gira tronco, cabeça e braços de uma pose pronta, como um grupo, mais `extra` graus em torno de `pivot` (px)."""
    out = dict(parts)
    for part in ("torso", "head", "right_arm", "left_arm"):
        point = add(PIVOT[part], parts[part]["position"])
        moved = add(pivot, rotate(extra, subtract(point, pivot)))
        out[part] = {"position": rounded(subtract(moved, PIVOT[part]))}
        if part != "head":  # a cabeça não tem rotação na animação
            out[part]["rotation"] = rounded(compose(extra, parts[part]["rotation"]))
    return out


def leg(rotation, hip=(0, 0, 0), lift=None):
    """Uma perna presa ao quadril deslocado. Com `lift`, a altura é ajustada para a sola ficar `lift` px do chão.

    É o jeito de abaixar o corpo sem dobrar o joelho: o tronco desce e o topo da perna, reta, entra nele, como nas
    poses aprovadas (a perna só encurta 2 px inclinando ~44 graus). Dê à perna 0,15 px para dentro e alguns graus de
    Z, como elas, para as faces não coincidirem com as do tronco. Com `lift` alto a perna solta do quadril.
    """
    position = list(hip)
    if lift is not None:
        position[1] = lift - LEG - sole(rotation)
    return {"rotation": rounded(rotation), "position": rounded(position)}


def sole(rotation):
    """Altura do ponto mais baixo da sola em relação ao topo da perna (negativa)."""
    return min(rotate(rotation, (x, -LEG, z))[1] for x in (-2, 2) for z in (-2, 2))


def mirrored(parts):
    """A mesma pose do outro lado: troca direita/esquerda e inverte rotação Y/Z e posição X."""
    swap = {"right_arm": "left_arm", "left_arm": "right_arm", "right_leg": "left_leg", "left_leg": "right_leg"}
    out = {}
    for part, channels in parts.items():
        new = {}
        if "rotation" in channels:
            x, y, z = channels["rotation"]
            new["rotation"] = [x, -y, -z]
        if "position" in channels:
            x, y, z = channels["position"]
            new["position"] = [-x, y, z]
        out[swap.get(part, part)] = new
    return out


def rounded(v):
    return [round(c, 2) + 0.0 for c in v]


# --- cotovelo -------------------------------------------------------------------------------------------------------
# O canal `bend` (graus) dobra o antebraço no meio do braço (`client/ElbowBend` no jogo, `<braço>_bend` no Blockbench).
# Negativo = antebraço para a frente, o sinal da rotação X do braço.
ELBOW = 4              # do pivô do ombro ao cotovelo (px)
HAND = 9               # e ao centro da mão


def arm_centre(part):
    """X do eixo do braço em relação ao pivô dele (a caixa não é centrada no pivô)."""
    return 1.0 if part == "left_arm" else -1.0


def bent(bend, v):
    """Um ponto do antebraço reto (em relação ao pivô do ombro, sem a rotação do braço) com o cotovelo dobrado."""
    x, y, z = rotate((bend, 0, 0), (v[0], v[1] + ELBOW, v[2]))
    return x, y - ELBOW, z


def euler(m):
    """[x, y, z] em graus da matriz `m` (a volta de `matrix`)."""
    flip = (1, -1, 1)
    m = [[flip[i] * m[i][j] * flip[j] for j in range(3)] for i in range(3)]
    y = math.asin(max(-1.0, min(1.0, -m[2][0])))
    return [math.degrees(v) for v in (math.atan2(m[2][1], m[2][2]), y, math.atan2(m[1][0], m[0][0]))]


def dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def scale(a, s):
    return tuple(p * s for p in a)


def unit(a):
    return scale(a, 1 / math.sqrt(dot(a, a)))


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def reach(part, shoulder, target, pole, max_bend=115.0):
    """Braço de dois ossos: (rotação [x, y, z], bend, falta em px) que põe o centro da mão em `target`.

    `shoulder` é onde está o pivô do braço; `pole`, a direção para onde o cotovelo aponta. O que o braço não alcança
    (longe demais, ou perto demais para `max_bend`) volta em `falta`.
    """
    upper, fore = ELBOW, HAND - ELBOW
    offset = (arm_centre(part), 0, 0)
    m = matrix((0, 0, 0))
    for _ in range(12):  # o eixo do braço fica ao lado do pivô e gira com ele: converge em poucas voltas
        root = add(shoulder, apply(m, offset))
        line = subtract(target, root)
        length = math.sqrt(dot(line, line))
        cosine = (length ** 2 - upper ** 2 - fore ** 2) / (2 * upper * fore)
        flex = math.degrees(math.acos(max(math.cos(math.radians(max_bend)), min(1.0, cosine))))
        hand = rotate((-flex, 0, 0), (0, -fore, 0))
        hand = (0, hand[1] - upper, hand[2])
        # Base do braço: a linha ombro-mão e, perpendicular a ela, o lado do cotovelo.
        side = subtract(pole, scale(unit(line), dot(pole, unit(line))))
        world = unit(line), unit(side)
        local = unit(hand), unit(subtract((0, 0, 1), scale(unit(hand), unit(hand)[2])))
        world, local = (world + (cross(*world),)), (local + (cross(*local),))
        m = tuple(tuple(sum(world[k][i] * local[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    there = add(add(shoulder, apply(m, offset)), apply(m, hand))
    return euler(m), -flex, math.dist(there, target)
