#!/usr/bin/env python3
"""Gera as poses de PERFIL para a parede, `cover_wall_*` (alta) e `cover_low_*` (1 bloco), e `cover_corner_aim_*` (quina).

Tudo sai do `rig.py`, que gira tronco, cabeça e braços como UM grupo em torno do quadril: o ombro nunca descola.

Lados (os de `CoverBodyLock`): `_right` = o corpo olha para a direita de quem está de COSTAS para a parede, ou seja, a
parede fica à direita do corpo (o braço direito é o da parede). `_left` é o espelho. Nas poses da quina, `_outleft` /
`_outright` é o lado para onde o corpo sai, visto por quem olha para a parede (o inverso). `_lh` = arco na mão esquerda.

- `cover_wall_idle_<lado>`: respirando, 2 s. `cover_wall_walk_<lado>`: andando para a frente ao longo da parede, 12 ticks.
- `cover_draw_idle_[lh_]<lado>`, `cover_draw_walk_[lh_]<lado>`: de pé no perfil da parede alta, com o arco baixo (flecha para
  o chão) e a corda puxada para cima, onde não dá para espiar. Chegar e sair dessa pose: `gerar_transicoes.py` (`cover_trans_draw_*`).
- `cover_low_idle_<lado>`, `cover_low_walk_<lado>`: o agachado APROVADO (`cover_idle`, `cover_walk`) posto de perfil:
  tronco, cabeça e braços são os dele, só afastados da parede e com o braço desse lado recolhido. Andando, as pernas são
  refeitas para o pé de apoio não patinar (o perfil fica sempre à vista da câmera).
- `cover_corner_aim_<out>[_lh]`: corpo inclinado e deslocado para fora pelo quadril, pés plantados, braços na mira.

No jogo o corpo de perfil é virado 75 graus pela trava (`CoverBodyLock`): o centro do jogador fica a 5,3 px da face da
parede, então o corpo todo é afastado `AWAY` px dela. O quadril desce `DROP` px e os joelhos flexionam (`rig.stand`): os pés
ficam plantados, um à frente e outro atrás no sentido da parede.

Verifique antes de gerar: `python3 docs/animacoes/verificar_poses.py`.
Escreve os JSONs do mod e, com `--bbmodel`, as mesmas animações em `stealthcover_player.bbmodel`.

Uso: python3 docs/animacoes/gerar_parede.py [--bbmodel]
"""
import math
import sys

import gerar_mira as gm
import rig

# --- corpo ---
# Quanto o quadril (e com ele o grupo todo) desce, em pixels. Em pé = 32 px de altura.
DROP = 2.2
# --- de perfil (valores do lado `_right`: a parede fica à direita do corpo, ou seja, em -X) ---
# Afastamento do corpo todo da parede (px, para a esquerda do corpo). O centro está a 5,3 px da face, e o braço do lado da
# parede iria 3 px para dentro dela.
AWAY = 3.2
LEAN = 6.0             # tronco inclinado para a frente (graus)
WALL_ARM = (-2.0, 0, 0)     # braço do lado da parede: quase vertical, rente ao corpo
FREE_ARM = (-8.0, 0, -4.0)  # braço de fora, solto, 8 graus à frente e um pouco aberto
FRONT_FOOT = (2.9, 0, -3.6)  # pé da frente (o de fora) e o de trás: (x a partir do meio do corpo, altura, z) em px
BACK_FOOT = (-2.4, 0, 2.0)
BREATH = [0.0, 0.1, 0.2, 0.1, 0.0]   # quanto o peito avança em cada keyframe de 0,5 s

# --- andando de perfil ---
WALK_TICKS = 12
TRAVEL_OFF = math.radians(15)         # o corpo está virado 75 graus: o caminho faz 15 graus com a frente dele
STEP = 0.09 * (WALK_TICKS / 2) * rig.PX_PER_BLOCK * math.cos(TRAVEL_OFF)  # px que o pé de apoio recua em meio ciclo
STEP_CENTRE = 0.2     # o meio do passo, em relação ao quadril (px)
SWAY_LEAN = 1.0        # balanço do tronco a cada passo (graus)
BOB = 0.35             # o quadril sobe sobre a perna de apoio e desce com as duas no chão (px)
WALK_DROP = 0.5        # andando, o quadril mais baixo que parado: passo furtivo, e as pernas nunca travam (px)
LIFT = 1.5             # o pé que avança sobe (px)
ARM_SWING = 12.0       # balanço máximo dos braços (graus); o do lado da parede, metade
# Andando, o corpo está virado 75 graus: o caminho faz 15 graus com a frente dele, então o pé de apoio também recua de lado
# (para longe da parede) no corpo, na mesma proporção. Sem isso ele patina de lado.
LATERAL = math.sin(TRAVEL_OFF) / math.cos(TRAVEL_OFF)

# --- arco puxado de perfil (valores com o arco na mão DIREITA; com ele na esquerda, X, Y e Z de lado trocados) ---
# A flecha do arco do jogo corre ao longo do antebraço que o segura, então a corda puxada fica perto do peito. A mão da corda
# é posta NA corda em todos os quadros (`rig.reach`: ombro, cotovelo e mão), e quem puxa é o corpo: o ombro vai à frente para
# alcançar, depois o tronco abre, o peito endireita e o cotovelo recua.
DRAW_REACH = (12.0, 10.0)         # alcançando a corda: tronco à frente e ombro da corda à frente (graus de X e Y)
DRAW_OPEN = (-5.0, -24.0)        # corda puxada: o peito endireita e abre, o ombro da corda vai para trás
DRAW_BOW = (-40.0, -26.0, 0)      # braço do arco: baixo, à frente do corpo; a flecha aponta para o chão
DRAW_BOW_BEND = -9.0            # o cotovelo dele nunca trava
DRAW_NOCK = -11.0                 # onde a corda está ao longo desse braço (px do ombro; a mão dele está em -11): solta
DRAW_FULL = -3.4                 # e puxada
DRAW_SIDE = 4.0                  # a mão da corda fica ao lado do braço do arco (px)
DRAW_ELBOW = (0.65, 0.0, 0.8)     # para onde o cotovelo da corda aponta, puxada: para fora e para trás
DRAW_ELBOW_WALL = (0.5, -0.8, 0.3) # o mesmo quando esse braço é o do lado da parede: sem espaço para abrir, ele desce rente ao corpo
DRAW_CHEST = 4.4                 # a mão passa à frente do peito, nunca por dentro dele (px do centro do tronco)
DRAW_TREMOR = 0.25               # a corda pesa: a mão dela treme (px)

# --- agachado de perfil, muro de 1 bloco (valores de `_right`) ---
LOW_AWAY = 3.2         # afastamento da parede (px)
LOW_WALL_ARM_Z = 1.0   # abertura do braço do lado da parede (7 a 8 graus no agachado aprovado)
# Parado, o corpo não é uma estátua de perfil: o peito abre um pouco para longe da parede, o tronco pende para ela, e os
# dois oscilam devagar (4 s) por cima da respiração. A cabeça encolhe entre os ombros; para onde ela olha é do código
# (`CoverBodyLock`, LOW_HEAD_*).
LOW_TWIST, LOW_TWIST_SWAY = -7.0, 2.0   # graus de Y (negativo = para longe da parede)
LOW_ROLL, LOW_ROLL_SWAY = -2.0, 1.0     # graus de Z (negativo = para a parede)
LOW_IDLE_SECONDS = 4
LOW_HIP = (0, 3.5, 1.6)                 # quadril do agachado aprovado: o ponto em torno do qual o tronco gira
LOW_HEAD_TUCK = (0, -0.7, 0.7)          # a cabeça um pouco para baixo e para trás
LOW_RISE, LOW_TIP = 0.7, 2.0            # em relação ao aprovado: quadril mais alto (px) e tronco mais inclinado (graus)
LOW_FRONT_FOOT = (3.0, 0, -6.0)         # agachado: pé de fora à frente, com a canela em pé; o outro mais perto do quadril
LOW_BACK_FOOT = (-2.6, 0, -2.4)
LOW_WALK_RISE, LOW_WALK_TIP = 2.6, 11.0  # andando, um pouco mais alto e inclinado: as pernas precisam de curso
LOW_WALK_TICKS = 10                     # passos mais curtos e rápidos que de pé: agachada, a perna tem menos curso
LOW_STEP = STEP * LOW_WALK_TICKS / WALK_TICKS
LOW_STEP_CENTRE = -4.3                  # o meio do passo (z, px)
LOW_LIFT = 2.2         # o pé que avança sobe (px)

# --- mira pela quina (valores de `_outleft`: o corpo sai para a esquerda, +X) ---
AIM_DROP = 2.0         # centro dos braços estendidos em ~1,17 bloco, onde nasce a flecha
AIM_SHIFT = 3.5        # deslocamento do grupo de cima para fora (px)
AIM_TILT = 10.0        # inclinação lateral do grupo de cima para fora (graus de Z)
AIM_LEAN = 3.0         # e um pouco à frente
AIM_BREATH = [0.0, 0.05, 0.1, 0.05, 0.0]
# O peso vai para a perna de fora, que dobra; a de dentro fica mais esticada, firmando. Pés sob o quadril deslocado.
AIM_OUTER_FOOT = (2.6, 0, -1.2)         # (x a partir do quadril, altura, z)
AIM_INNER_FOOT = (-2.6, 0, 1.0)


def keyed(times, frames):
    """{parte: {canal: {tempo: {"vector": [...]}}}} a partir de um quadro por tempo; canal constante = uma tecla só."""
    bones = {}
    for index, frame in enumerate(frames):
        for part, channels in frame.items():
            for channel, vector in channels.items():
                bones.setdefault(part, {}).setdefault(channel, []).append((times[index], vector))
    out = {}
    for part, channels in bones.items():
        out[part] = {}
        for channel, keys in channels.items():
            if all(v == keys[0][1] for _, v in keys):
                keys = keys[:1]
                keys = [("0", keys[0][1])]
            out[part][channel] = {gm.fmt_time(t) if not isinstance(t, str) else t: {"vector": v} for t, v in keys}
    return out


def stance(front, back, x):
    """Os pés de perfil `_right`: o esquerdo (de fora) à frente, o direito (da parede) atrás; `x` é o meio do corpo."""
    return {"left_leg": (x + front[0], *front[1:]), "right_leg": (x + back[0], *back[1:])}


def wall_idle():
    """Parado de perfil: respiração de 2 s, só o peito vai e volta."""
    times = ["0", "0.5", "1", "1.5", "2"]
    frames = []
    for c in BREATH:
        frame = rig.upper(lean=(LEAN + 10 * c, 0, 0), hip=(AWAY, -DROP, 0), right_arm=WALL_ARM, left_arm=FREE_ARM)
        rig.stand(frame, stance(FRONT_FOOT, BACK_FOOT, AWAY))
        frames.append(frame)
    return {"animation_length": 2, "loop": True, "bones": keyed(times, frames)}


def swing(u):
    """O pé no ar, de +1 (atrás) a -1 (à frente): sai e pousa devagar, para o joelho não esticar de uma vez."""
    return 0.5 * math.cos(math.pi * u) + 0.5 * (1 - 2 * u)


def walk_step(k):
    """Um quadro do passo de perfil: (pés, subida do quadril, balanço do tronco, z do pé direito, do esquerdo)."""
    p = (k % WALK_TICKS) / WALK_TICKS
    # Uma perna apoia (o pé recua no corpo, devagar e sem patinar) enquanto a outra avança e sobe.
    # `a` percorre o ciclo da perna da parede (direita); a esquerda está meio ciclo adiante.
    def foot(phase):
        """(z do pé em px, altura da sola): apoio na primeira metade do ciclo, balanço na segunda."""
        if phase < 0.5:
            return -STEP / 2 + STEP * (phase / 0.5), 0.0
        u = (phase - 0.5) / 0.5
        return STEP / 2 * swing(u), LIFT * math.sin(math.pi * u)

    z_right, lift_right = foot(p)
    z_left, lift_left = foot((p + 0.5) % 1)
    # O pé desliza de lado junto com o recuo (`z` anda de -STEP/2 a +STEP/2: `x` acompanha, para longe da parede).
    x_right, x_left = z_right * LATERAL, z_left * LATERAL
    bob = -BOB * math.cos(4 * math.pi * p) - WALK_DROP
    sway = SWAY_LEAN * math.sin(4 * math.pi * p)
    feet = {"right_leg": (AWAY - 2.8 + x_right, lift_right, STEP_CENTRE + z_right),
            "left_leg": (AWAY + 2.8 + x_left, lift_left, STEP_CENTRE + z_left)}
    return feet, bob, sway, z_right, z_left


def wall_walk():
    """Andando para a frente de perfil: passos curtos e furtivos; os braços balançam pouco."""
    ticks = WALK_TICKS
    amp = STEP / 2
    times = [gm.fmt_time(k * 0.05) for k in range(ticks + 1)]
    frames = []
    for k in range(ticks + 1):
        feet, bob, sway, z_right, z_left = walk_step(k)
        # Os braços balançam ao contrário da perna do mesmo lado; o da parede só metade.
        right_arm = (WALL_ARM[0] - 0.5 * ARM_SWING * z_right / amp, WALL_ARM[1], WALL_ARM[2])
        left_arm = (FREE_ARM[0] - ARM_SWING * z_left / amp, FREE_ARM[1], FREE_ARM[2])
        frame = rig.upper(lean=(LEAN + sway, 0, 0), hip=(AWAY, -DROP + bob, 0), right_arm=right_arm, left_arm=left_arm)
        rig.stand(frame, feet)
        frames.append(frame)
    return {"animation_length": round(ticks * 0.05, 4), "loop": True, "bones": keyed(times, frames)}


def draw_frame(left_handed, walk_tick=None, bow=1.0, nock=1.0, pull=1.0, open=1.0, lean=0.0, tremor=0.0):
    """Um quadro do arco de perfil (parede à direita), de 0 (o perfil parado) a 1: `bow`, quanto o braço do arco desceu à
    posição; `nock`, quanto a mão da corda chegou a ela (e o ombro foi atrás); `pull`, quanto a corda foi puxada; `open`,
    quanto o tronco abriu."""
    def blend(a, b, s):
        return tuple(p + (q - p) * s for p, q in zip(a, b))

    s = -1.0 if left_handed else 1.0
    bow_arm, string_arm = ("left_arm", "right_arm") if left_handed else ("right_arm", "left_arm")
    bow_rest, string_rest = (FREE_ARM, WALL_ARM) if left_handed else (WALL_ARM, FREE_ARM)
    bob = sway = 0.0
    feet = stance(FRONT_FOOT, BACK_FOOT, AWAY)
    if walk_tick is not None:
        feet, bob, sway, _, _ = walk_step(walk_tick)
    going = nock * (1 - open)
    group = (LEAN + lean + sway * 0.5 + DRAW_REACH[0] * going + DRAW_OPEN[0] * open,
             s * (DRAW_REACH[1] * going + DRAW_OPEN[1] * open), 0)
    frame = rig.upper(lean=group, hip=(AWAY, -DROP + bob, 0), **{bow_arm: bow_rest, string_arm: string_rest})

    def shoulder(arm):
        return rig.add(rig.PIVOT[arm], frame[arm]["position"])

    # O braço do arco é posto no mundo, não no tronco: o peito abre e o arco continua apontando para o mesmo lugar.
    x, y, z = DRAW_BOW
    held = blend(frame[bow_arm]["rotation"], (x, s * y, s * z), bow)
    bow_bend = DRAW_BOW_BEND * bow

    def on_string(along):
        local = rig.bent(bow_bend, (s * DRAW_SIDE, along, 0))
        return rig.add(shoulder(bow_arm), rig.rotate(held, local))

    hanging = rig.add(shoulder(string_arm), rig.rotate(frame[string_arm]["rotation"],
                                                       (rig.arm_centre(string_arm), -rig.HAND + 0.1, 0)))
    target = blend(hanging, on_string(DRAW_NOCK + (DRAW_FULL - DRAW_NOCK) * pull), nock)
    # No espaço do tronco: à frente do peito, tanto mais quanto mais a mão entrou da lateral para o meio do corpo.
    chest = rig.add(rig.PIVOT["torso"], frame["torso"]["position"])
    turned = rig.matrix(group)
    x, y, z = rig.apply(tuple(zip(*turned)), rig.subtract(target, chest))
    inward = min(1.0, max(0.0, (6.5 - s * x) / 3))
    target = rig.add(chest, rig.apply(turned, (x, y, z + min(0.0, -DRAW_CHEST - z) * inward)))
    target = rig.add(target, (0, tremor, tremor * 0.6))
    out, up, back = DRAW_ELBOW_WALL if left_handed else DRAW_ELBOW
    pole = blend((0, 0, 1), (s * out, up, back), nock)
    rotation, bend, missed = rig.reach(string_arm, shoulder(string_arm), target, pole)
    DRAW_MISSED.append(missed)
    frame[bow_arm] = {"rotation": rig.rounded(held), "position": frame[bow_arm]["position"], "bend": rig.rounded((bow_bend, 0, 0))}
    frame[string_arm] = {"rotation": rig.rounded(rotation), "position": frame[string_arm]["position"], "bend": rig.rounded((bend, 0, 0))}
    return rig.stand(frame, feet)


DRAW_MISSED = []  # quanto faltou para a mão chegar à corda em cada quadro gerado (px), para conferência


def wall_draw(left_handed, walking):
    """Segurando a corda puxada: parado, respira curto e a mão treme; andando, só as pernas se mexem."""
    if walking:
        ticks = range(WALK_TICKS + 1)
        return {"animation_length": round(WALK_TICKS * 0.05, 4), "loop": True,
                "bones": keyed([gm.fmt_time(k * 0.05) for k in ticks], [draw_frame(left_handed, walk_tick=k) for k in ticks])}
    times, frames = [], []
    for k in range(33):
        time = k * 0.0625
        frames.append(draw_frame(left_handed, lean=0.8 * (1 - math.cos(math.pi * time)) / 2,
                                 tremor=DRAW_TREMOR * math.sin(8 * math.pi * time) * math.sin(math.pi * time / 2)))
        times.append(gm.fmt_time(time))
    return {"animation_length": 2, "loop": True, "bones": keyed(times, frames)}


def approved(name):
    """Uma animação aprovada, feita à mão (`base/`)."""
    import gerar_pernas
    return gerar_pernas.base(name)


def low_upper(source):
    """Os canais de uma animação agachada aprovada, com o corpo afastado da parede e o braço desse lado recolhido."""
    bones = {}
    for part, channels in source["bones"].items():
        bones[part] = {}
        for channel, keys in channels.items():
            bones[part][channel] = {}
            for time, value in keys.items():
                x, y, z = value["vector"]
                if channel == "position":
                    x = round(x + LOW_AWAY, 2)
                elif part == "right_arm":
                    z = LOW_WALL_ARM_Z
                bones[part][channel][time] = {"vector": [x, y, z]}
    return bones


def low_idle():
    import verificar_poses as vp
    source = approved("cover_idle")
    bones = low_upper(source)
    pivot = rig.add(LOW_HIP, (LOW_AWAY, 0, 0))
    times, frames = [], []
    for k in range(LOW_IDLE_SECONDS * 4 + 1):
        time = k * 0.25
        sway = math.sin(2 * math.pi * time / LOW_IDLE_SECONDS)
        pose = {part: {channel: list(vp.sample(keys, time % source["animation_length"]))
                       for channel, keys in channels.items()} for part, channels in bones.items()}
        pose["head"]["position"] = list(rig.add(pose["head"]["position"], LOW_HEAD_TUCK))
        times.append(gm.fmt_time(time))
        pose = rig.turn_upper(pose, (0, LOW_TWIST + LOW_TWIST_SWAY * sway, LOW_ROLL + LOW_ROLL_SWAY * sway), pivot)
        pose = rig.lower(pose, (0, LOW_RISE, 0), LOW_TIP)
        frames.append(rig.stand(pose, stance(LOW_FRONT_FOOT, LOW_BACK_FOOT, LOW_AWAY)))
    return {"animation_length": LOW_IDLE_SECONDS, "loop": True, "bones": keyed(times, frames)}


def low_walk():
    """O `cover_walk` de perfil. No aprovado o pé de apoio recua menos do que o jogador anda; aqui, o mesmo tanto."""
    import verificar_poses as vp
    source = approved("cover_walk")
    bones = low_upper(source)
    times, frames = [], []
    for k in range(LOW_WALK_TICKS + 1):
        p = (k % LOW_WALK_TICKS) / LOW_WALK_TICKS

        def foot(phase):
            if phase < 0.5:  # avança (a perna direita começa atrás, como no aprovado)
                u = phase / 0.5
                return LOW_STEP / 2 * swing(u), LOW_LIFT * math.sin(math.pi * u)
            return -LOW_STEP / 2 + LOW_STEP * (phase - 0.5) / 0.5, 0.0

        pose = {part: {channel: list(vp.sample(keys, p * source["animation_length"])) for channel, keys in channels.items()}
                for part, channels in bones.items()}
        feet = {}
        for part, phase in (("right_leg", p), ("left_leg", (p + 0.5) % 1)):
            z, lift = foot(phase)
            feet[part] = (LOW_AWAY + rig.side_of(part) * 2.8 + z * LATERAL, lift, LOW_STEP_CENTRE + z)
        frame = rig.stand(rig.lower(pose, (0, LOW_WALK_RISE, 0), LOW_WALK_TIP), feet)
        times.append(gm.fmt_time(k * 0.05))
        frames.append(frame)
    return {"animation_length": round(LOW_WALK_TICKS * 0.05, 4), "loop": True, "bones": keyed(times, frames)}


def corner_aim(left_handed):
    """Mira pela quina saindo para a ESQUERDA do corpo (`_outleft`). Mão direita = arco na direita (a de dentro, a crítica)."""
    times = ["0", "0.5", "1", "1.5", "2"]
    bow, string = ("left_arm", "right_arm") if left_handed else ("right_arm", "left_arm")
    rotations = {}
    for bone, rotation in ((bow, gm.BOW_ARM), (string, gm.STRING_ARM)):
        x, y, z = rotation
        rotations[bone] = (x, -y, -z) if left_handed else (x, y, z)
    frames = []
    for c in AIM_BREATH:
        frame = rig.upper(lean=(AIM_LEAN + 4 * c, 0, AIM_TILT), hip=(AIM_SHIFT, -AIM_DROP, 0),
                          right_arm=rotations["right_arm"], left_arm=rotations["left_arm"])
        frame = rig.stand(frame, stance(AIM_OUTER_FOOT, AIM_INNER_FOOT, AIM_SHIFT))
        frames.append(frame)
    return {"animation_length": 2, "loop": True, "bones": keyed(times, frames)}


def build():
    made = {}
    for side, mirror in (("right", False), ("left", True)):
        for name, animation in (("idle", wall_idle()), ("walk", wall_walk())):
            made[f"cover_wall_{name}_{side}"] = mirrored(animation) if mirror else animation
        for name, animation in (("idle", low_idle()), ("walk", low_walk())):
            made[f"cover_low_{name}_{side}"] = mirrored(animation) if mirror else animation
    for name, walking in (("idle", False), ("walk", True)):
        made[f"cover_draw_{name}_right"] = wall_draw(False, walking)
        made[f"cover_draw_{name}_lh_right"] = wall_draw(True, walking)
        made[f"cover_draw_{name}_left"] = mirrored(made[f"cover_draw_{name}_lh_right"])
        made[f"cover_draw_{name}_lh_left"] = mirrored(made[f"cover_draw_{name}_right"])
    # Sair pela esquerda com o arco na direita é o par (outleft, rh) e, espelhado, (outright, lh).
    right, left = corner_aim(False), corner_aim(True)
    made["cover_corner_aim_outleft"] = right
    made["cover_corner_aim_outleft_lh"] = left
    made["cover_corner_aim_outright"] = mirrored(left)
    made["cover_corner_aim_outright_lh"] = mirrored(right)
    return made


def mirrored(animation):
    """A mesma animação do outro lado: troca direita/esquerda e inverte rotação Y/Z e posição X."""
    swap = {"right_arm": "left_arm", "left_arm": "right_arm", "right_leg": "left_leg", "left_leg": "right_leg"}
    bones = {}
    for part, channels in animation["bones"].items():
        new = {}
        for channel, keys in channels.items():
            new[channel] = {}
            for time, value in keys.items():
                x, y, z = value["vector"]
                new[channel][time] = {"vector": {"rotation": [x, -y + 0.0, -z + 0.0], "position": [-x + 0.0, y, z], "bend": [x, y, z]}[channel]}
        bones[swap.get(part, part)] = new
    return {"animation_length": animation["animation_length"], "loop": animation["loop"], "bones": bones}


OLD = ("cover_wall_idle", "cover_wall_strafe_left", "cover_wall_strafe_right")


def main():
    made = build()
    for name, animation in made.items():
        gm.write_json(name, animation)
        print(name)
    for old in OLD:  # as poses de costas, que esta geração substitui
        path = gm.DIR / f"{old}.json"
        if path.exists():
            path.unlink()
            print("removido", path.name)
    if "--bbmodel" in sys.argv:
        gm.write_bbmodel(made, lambda name: name.startswith(("cover_wall_", "cover_low_", "cover_draw_", "cover_corner_")))


if __name__ == "__main__":
    main()
