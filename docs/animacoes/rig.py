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
# O canal `bend` (graus) dobra o antebraço no meio do braço (`client/LimbBend` no jogo, `<braço>_bend` no Blockbench).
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


# --- joelho ---------------------------------------------------------------------------------------------------------
# O `bend` de uma perna dobra a canela no meio dela (`client/LimbBend` no jogo, `<perna>_bend` no Blockbench). Positivo =
# canela para trás, o único lado para onde um joelho dobra. No jogo o tornozelo desfaz a inclinação da canela e o pé fica
# reto no chão até `ANKLE_FORWARD` graus, o quanto um tornozelo dobra; dali o calcanhar sobe junto com a canela. Para trás
# (a perna estendida à frente) são `ANKLE_BACK`, e dali sobe a ponta do pé. (No Blockbench não há tornozelo.)
LEGS = ("right_leg", "left_leg")
KNEE = 6
ANKLE = 10
ANKLE_FORWARD, ANKLE_BACK = 40.0, 30.0
ROLL_FROM, ROLL_UNTIL = 65.0, 90.0   # canela quase deitada: o pé deixa de ficar nivelado de lado
MAX_KNEE = 120.0       # graus; mais que isso e a coxa e a canela não cabem uma na outra
SOFT_KNEE = 12.0        # e o mínimo: com o corpo abaixado um joelho nunca trava
HIP_X = 1.9            # do meio do tronco ao eixo de cada perna, dobrada (0,1 px para dentro: as faces não coincidem)
HIP_INSET = 1.5        # quanto o topo da perna entra no tronco, com o corpo abaixado (some com ele de pé)
HIP_BACK = 1.0         # e quanto vai para trás com o tronco deitado para a frente (px)
KNEES_OUT = 0.12       # os joelhos abrem um pouco, na direção dos pés


def side_of(part):
    """+1 para o lado esquerdo do corpo (+X), -1 para o direito."""
    return 1.0 if part.startswith("left") else -1.0


def shin_lean(rotation, bend):
    return rotation[0] + bend


def heel_lift(lean):
    """A inclinação que sobra para o pé (graus): positiva, calcanhar no alto; negativa, ponta do pé no alto."""
    return lean - min(ANKLE_FORWARD, max(-ANKLE_BACK, lean))


def ankle_turn(rotation, bend):
    """A matriz do tornozelo: desfaz a inclinação da canela para a frente e para o lado, e o pé fica reto no chão. Com a
    canela muito inclinada, menos: o calcanhar sobe."""
    lean = shin_lean(rotation, bend)
    level = min(1.0, max(0.0, (ROLL_UNTIL - abs(lean)) / (ROLL_UNTIL - ROLL_FROM)))  # de lado, mesmo na ponta do pé
    m = matrix((-lean, 0, 0))
    for turn in ((0, -rotation[1], 0), (0, 0, -rotation[2] * level), (0, rotation[1], 0), (heel_lift(lean), 0, 0)):
        n = matrix(turn)
        m = tuple(tuple(sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return m


def limb(part, rotation, bend, v):
    """Um ponto da caixa reta de um braço ou perna (em relação ao pivô, sem rotação) com a junta dobrada."""
    joint = KNEE if part in LEGS else ELBOW
    if not bend or v[1] >= -joint:
        return v
    x, y, z = v
    if part in LEGS and y < -ANKLE:
        x, y, z = apply(ankle_turn(rotation, bend), (x, y + ANKLE, z))
        y -= ANKLE
    x, y, z = rotate((bend, 0, 0), (x, y + joint, z))
    return x, y - joint, z


def limb_point(part, pose, v):
    """O mesmo ponto no mundo; `pose` = {rotation, position, bend} da parte."""
    rotation, bend = pose.get("rotation", (0, 0, 0)), pose.get("bend", (0,))[0]
    return add(add(PIVOT[part], pose.get("position", (0, 0, 0))), rotate(rotation, limb(part, rotation, bend, v)))


SOLE_CORNERS = [(x, -LEG, z) for x in (-2, 2) for z in (-2, 2)]


def foot_of(part, pose):
    """(x, altura do ponto mais baixo da sola, z) do pé."""
    x, _, z = limb_point(part, pose, (0, -LEG, 0))
    return x, min(limb_point(part, pose, c)[1] for c in SOLE_CORNERS), z


def plant(torso, part, foot, knees_out=KNEES_OUT):
    """A perna que vai do quadril de `torso` ({rotation, position}) ao pé `foot` = (x, altura da sola, z).

    Devolve ({rotation, position, bend}, falta). Um pé longe demais fica mais perto, e um perto demais, mais à frente, sem
    sair da altura pedida; `falta` é esse tanto (px).

    O tornozelo depende da inclinação da canela (que levanta o calcanhar) e ela depende dele: procura-se a inclinação que
    fecha. Com o pé atrás do quadril pode haver duas; vale a maior, joelho dobrado e calcanhar alto, e nunca a outra, para o
    joelho não saltar de uma para a outra entre dois quadros."""
    side = side_of(part)
    neck = add(PIVOT["torso"], torso["position"])
    base = add(neck, rotate(torso["rotation"], (0, -12, 0)))
    low = min(1.0, max(0.0, (12 - base[1]) / 2))
    joint = add(neck, rotate(torso["rotation"], (side * (2 - (2 - HIP_X) * low), -12, 0)))
    # Para cima, e não ao longo do tronco, e um pouco atrás: com o corpo inclinado é a coxa que fecha o quadril por trás.
    hip = add(joint, (0, HIP_INSET * low, HIP_BACK * low * max(0.0, math.sin(math.radians(torso["rotation"][0])))))
    forward = rotate((0, torso["rotation"][1], 0), (side * knees_out, 0, -1))
    shin, sole = ANKLE - KNEE, LEG - ANKLE

    def reach_of(flex):
        return math.sqrt(KNEE ** 2 + shin ** 2 + 2 * KNEE * shin * math.cos(math.radians(flex)))

    longest, closest = reach_of(SOFT_KNEE * low), reach_of(MAX_KNEE)

    def solve(lean):
        """A perna com o tornozelo onde uma canela inclinada `lean` graus o põe."""
        heel = math.radians(heel_lift(lean))
        ankle = [foot[0], foot[1] + 2 * math.sin(abs(heel)) + sole * math.cos(heel), foot[2] - sole * math.sin(heel)]
        line = subtract(ankle, hip)
        length = math.sqrt(dot(line, line))
        for limit, wrong in ((longest, length > longest), (closest, length < closest)):
            if wrong:  # o pé anda no chão até caber
                depth = math.sqrt(max(0.0, limit ** 2 - line[0] ** 2 - line[1] ** 2))
                ankle[2] = hip[2] + (depth if line[2] > 0 and limit == longest else -depth)
                line = subtract(ankle, hip)
                length = min(longest, max(closest, math.sqrt(dot(line, line))))
        cosine = (length ** 2 - KNEE ** 2 - shin ** 2) / (2 * KNEE * shin)
        flex = math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
        end = rotate((flex, 0, 0), (0, -shin, 0))
        own = unit((0, end[1] - KNEE, end[2]))
        along = unit(line)
        pole = unit(subtract(forward, scale(along, dot(forward, along))))
        front = unit(subtract((0, 0, -1), scale(own, -own[2])))
        world, local = (along, pole, cross(along, pole)), (own, front, cross(own, front))
        m = tuple(tuple(sum(world[k][i] * local[k][j] for k in range(3)) for j in range(3)) for i in range(3))
        return {"rotation": euler(m), "position": list(subtract(hip, PIVOT[part])), "bend": [flex, 0, 0]}

    def excess(lean):
        pose = solve(lean)
        return shin_lean(pose["rotation"], pose["bend"][0]) - lean

    high = 130.0
    while high > -90 and excess(high - 2) < 0:
        high -= 2
    under = high - 2
    for _ in range(30):
        middle = (under + high) / 2
        if excess(middle) < 0:
            high = middle
        else:
            under = middle
    pose = solve(high)
    return {channel: rounded(v) for channel, v in pose.items()}, math.dist(foot_of(part, pose), foot)


MISSED = []  # (falta, perna) de cada perna gerada, para conferência


def stand(frame, feet, knees_out=KNEES_OUT):
    """Põe as pernas em `frame` (que já tem o tronco), com os pés em `feet` = {perna: (x, altura, z)}."""
    for part in LEGS:
        frame[part], missed = plant(frame["torso"], part, feet[part], knees_out)
        MISSED.append((missed, part))
    return frame


def feet_of(frame):
    return {part: foot_of(part, frame[part]) for part in LEGS}


def hip_of(frame):
    """O meio da base do tronco."""
    return add(add(PIVOT["torso"], frame["torso"]["position"]), rotate(frame["torso"]["rotation"], (0, -12, 0)))


def lower(frame, shift=(0, 0, 0), lean=0.0):
    """O tronco, a cabeça e os braços de uma pose pronta, deslocados `shift` px e inclinados mais `lean` graus no quadril."""
    out = turn_upper(frame, (lean, 0, 0), hip_of(frame))
    for part in ("torso", "head", "right_arm", "left_arm"):
        out[part] = {**frame[part], **out[part]}
        out[part]["position"] = rounded(add(out[part]["position"], shift))
    return out
