#!/usr/bin/env python3
"""Gera as animações de TRANSIÇÃO entre poses de cobertura e as entradas para barricada ALTA.

Entradas (em laço, como `cover_enter_slide` e `cover_dash`, que continuam sendo as da barricada de 1 bloco):
- `cover_enter_wall_slide`: correndo até uma parede alta e freando de pé (derrapagem curta, braços abertos).
- `cover_enter_wall_dash`: chegando andando a uma parede alta (corrida curta, tronco mais ereto que o `cover_dash`).

Transições (`cover_trans_*`, UMA vez, sem laço): cada uma vai da pose de uma situação à pose da outra, e o jogo
(`CoverAnimations`) toca a transição e, ao fim, a animação de destino:
- `land_low_<slide|dash>_<lado>`, `land_wall_<slide|dash>_<lado>`: a chegada à cobertura; o corpo freia e assenta.
- `wall_to_crouch_<lado>`, `crouch_to_wall_<lado>`: o muro de 2 blocos vira 1 (o corpo agacha) e o contrário (levanta).
- `draw_<passo>_[lh_]<lado>`, `undraw_<passo>_[lh_]<lado>`: levantar o arco e puxar a corda de pé, atrás do muro alto, e
  baixar; `<passo>` é `idle` ou `walk` (só as pernas mudam, então dá para trocar de um para o outro no meio).
- `corner_out_<saida>[_lh]`, `corner_in_<saida>[_lh]`: do perfil à mira pela quina e a volta.
- `aim_rise_<lado>[_lh]`, `aim_drop_<lado>[_lh]`: levantar do agachado já mirando por cima de um muro de 1 bloco, e
  baixar. Têm coreografia própria (`aim_rise`, `aim_drop`), não são uma mistura simples.
- `exit_low_<lado>`, `exit_wall_<lado>`: sair da cobertura (levantar-se, descolar-se do muro).

Como são feitas: a pose de origem e a de destino são lidas dos JSONs (as aprovadas) ou geradas (`gerar_parede.py`) e
misturadas parte por parte em `s` de 0 a 1. `s` não é linear: tem curva de ritmo, ultrapassa um pouco o destino e volta
(o peso assenta), e os braços giram atrasados (`ARM_LAG`) em relação ao tronco, que arrasta o ombro junto (a posição do
braço acompanha o tronco, só a rotação atrasa: o ombro nunca descola). Os pés ficam no chão: a altura de cada perna é
refeita a cada quadro para a sola ficar onde a mistura das duas poses a deixa.

Os lados e nomes seguem `gerar_parede.py`: `<lado>` é o do perfil (`right`: muro à direita do corpo), `<saida>` é
`outleft` (perfil `right`) ou `outright` (perfil `left`).

Uso: python3 docs/animacoes/gerar_transicoes.py [--bbmodel]   (verifique antes: verificar_poses.py)
"""
import math
import sys

import gerar_mira as gm
import gerar_parede as gp
import gerar_pernas as legs
import rig
import verificar_poses as vp

TICK = 0.05
PARTS = tuple(rig.PIVOT)
LEGS = ("right_leg", "left_leg")
ARMS = ("right_arm", "left_arm")
# Depois da curva, a animação segura a pose final por este tempo: o fade para a animação seguinte sai dela.
HOLD_TICKS = 4
# Atraso dos braços (ticks) em relação ao tronco.
ARM_LAG = 1.5

# Duração de cada curva em ticks (o último ponto): as mesmas constantes de `CoverAnimations` (LAND_TICKS, DROP_TICKS...).
# Curvas de ritmo `s(tick)`: dos pontos (tick, s) por interpolação suave. O `s` passa de 1 e volta: o corpo assenta.
CURVES = {
    # Agachar: o quadril cai rápido, passa um pouco do ponto e assenta.
    "drop": [(0, 0), (1, 0.10), (3, 0.50), (5, 0.93), (6, 1.05), (8, 1.0)],
    # Levantar: sai devagar do agachado, estica um pouco além e assenta.
    "rise": [(0, 0), (1, -0.04), (3, 0.28), (5, 0.80), (7, 1.05), (8, 1.0)],
    # Chegar: o corpo freia e o peito bate no muro e volta (negativo = para trás).
    "land": [(0, 0), (2, 0.50), (4, 1.10), (6, 0.97), (7, 1.0)],
    # Sair pela quina e voltar: o corpo vai e assenta, mais rápido.
    "step": [(0, 0), (1, 0.18), (3, 0.72), (5, 1.04), (6, 1.0)],
    # Sair da cobertura: levanta e se solta do muro.
    "leave": [(0, 0), (1, -0.03), (3, 0.34), (6, 0.88), (8, 1.0)],
}


def smooth(points, tick):
    """Interpolação suave (cosseno) entre os pontos (tick, valor); fora do intervalo segura as pontas."""
    if tick <= points[0][0]:
        return points[0][1]
    for (t0, a), (t1, b) in zip(points, points[1:]):
        if tick <= t1:
            f = (tick - t0) / (t1 - t0)
            return a + (b - a) * (1 - math.cos(math.pi * f)) / 2
    return points[-1][1]


def snapshot(bones, time=0.0):
    """{parte: {rotation, position}} de uma animação em um instante."""
    out = {}
    for part in PARTS:
        channels = bones.get(part, {})
        out[part] = {"rotation": list(vp.sample(channels.get("rotation"), time)),
                     "position": list(vp.sample(channels.get("position"), time)),
                     "bend": list(vp.sample(channels.get("bend"), time))}
    out["feet"] = rig.feet_of(out)
    return out


def from_json(name, time=0.0):
    import json
    document = json.loads((gm.DIR / f"{name}.json").read_text(encoding="utf-8"))
    return snapshot(document["animations"][name]["bones"], time)


NEUTRAL = snapshot({})
# Trocando de lugar, um pé de cada vez sai do chão: (começo, fim) do passo do primeiro e do segundo, em fração da curva.
STEPS = ((0.0, 0.5), (0.5, 1.0))
LEAVE_STEPS = ((0.0, 0.42), (0.45, 0.85))   # saindo, os pés chegam antes de o corpo terminar de subir
STEP_LIFT = 1.8        # quanto o pé sobe no passo (px); menos se ele anda pouco


def lerp(a, b, s):
    return [p + (q - p) * s for p, q in zip(a, b)]


def footstep(a, b, u):
    """O pé entre `a` e `b` (x, altura, z), com `u` de 0 a 1: sobe e desce no caminho."""
    u = min(1.0, max(0.0, u))
    x, y, z = lerp(a, b, (1 - math.cos(math.pi * u)) / 2)
    return x, y + min(STEP_LIFT, 0.6 * math.hypot(b[0] - a[0], b[2] - a[2])) * math.sin(math.pi * u), z


def blend(source, target, s, s_arm):
    """Tronco e cabeça entre `source` e `target` com `s`; a rotação dos braços com `s_arm`, a posição com o tronco."""
    frame = {}
    for part in PARTS:
        if part in LEGS:
            continue
        a, b = source[part], target[part]
        frame[part] = {"rotation": rounded(lerp(a["rotation"], b["rotation"], s_arm if part in ARMS else s)),
                       "position": rounded(lerp(a["position"], b["position"], s))}
    frame["head"].pop("rotation")  # a cabeça segue a câmera: nunca tem rotação
    return frame


def rounded(v):
    return [round(c, 2) + 0.0 for c in v]


def clip(source, target, curve, lag=ARM_LAG, first=None):
    """Animação de UMA passada de `source` a `target`, quadro a quadro, mais a pose final segurada. `first` é a perna que dá
    o primeiro passo (sem ela, a que tem mais chão a andar). Na chegada (`land`) o corpo ainda vem: os pés vão com ele."""
    points = CURVES[curve]
    ticks = points[-1][0]
    start, end = source["feet"], target["feet"]
    if first is None:
        first = max(LEGS, key=lambda leg: math.dist(start[leg], end[leg]))
    frames, times = [], []
    # A chegada é rápida: meio tick entre as teclas, para a sola não afundar no meio do caminho.
    part_tick = 0.5 if curve == "land" else 1
    for k in [i * part_tick for i in range(round((ticks + HOLD_TICKS) / part_tick) + 1)]:
        s = smooth(points, k)
        feet = {}
        for leg in LEGS:
            if curve == "land":
                x, y, z = lerp(start[leg], end[leg], min(1.0, s))
                feet[leg] = (x, max(0.0, y), z)
            else:
                a, b = (LEAVE_STEPS if curve == "leave" else STEPS)[0 if leg == first else 1]
                feet[leg] = footstep(start[leg], end[leg], (k / ticks - a) / (b - a))
        frames.append(rig.stand(blend(source, target, s, smooth(points, k - lag)), feet))
        times.append(gm.fmt_time(k * TICK))
    return {"animation_length": round((ticks + HOLD_TICKS) * TICK, 4), "loop": False, "bones": gp.keyed(times, frames)}


# ----------------------------------------------------------------------------------------------------------------------
# Levantar para atirar por cima do muro de 1 bloco, e baixar. Cada parte tem o seu tempo.

RISE = {
    "ticks": 12,
    "body": [(0, 0), (2, -0.14), (5, 0.45), (8, 1), (10, 0.95), (12, 1)],      # encolhe, empurra o chão, assenta
    "lean": [(0, 0), (2, 5), (5, 9), (8, 0), (12, 0)],                        # graus a mais para a frente: o impulso
    "bow": [(0, 0), (3, 0.02), (6, 0.45), (9, 1.05), (11, 1)],                 # o arco vem de baixo, depois do corpo
    "string": [(0, 0), (4, 0.02), (7, 0.45), (10, 1.04), (12, 1)],             # a mão da corda chega por último
    "steps": ((1, 4.2), (4.4, 8)),                                                 # (de, até) do passo de cada pé
}
DROP_AIM = {
    "ticks": 10,
    "body": [(0, 0), (2, 0.10), (6, 1.07), (8, 1.01), (10, 1)],
    "lean": [(0, 0), (3, 6), (6, 5), (8, -1), (10, 0)],
    "bow": [(0, 0), (4, 0.75), (7, 1.04), (9, 1)],                             # o arco baixa antes do corpo
    "string": [(0, 0), (3, 0.75), (6, 1.04), (8, 1)],
    "steps": ((1, 4), (4, 7)),
}

def move(source, target, plan, first_leg, left_handed):
    """De `source` a `target` com os tempos de `plan`; `first_leg` é a perna que dá o primeiro passo."""
    bow = "left_arm" if left_handed else "right_arm"
    frames, times = [], []
    for k in range(plan["ticks"] + HOLD_TICKS + 1):
        s = smooth(plan["body"], k)
        frame = {}
        for part in PARTS:
            if part in LEGS:
                continue
            a, b = source[part], target[part]
            turn = smooth(plan["bow" if part == bow else "string"], k) if part in ARMS else s
            frame[part] = {"rotation": lerp(a["rotation"], b["rotation"], turn),
                           "position": lerp(a["position"], b["position"], s)}
        hip = rig.add(rig.add(rig.PIVOT["torso"], frame["torso"]["position"]),
                      rig.rotate(frame["torso"]["rotation"], (0, -12, 0)))
        frame = rig.turn_upper(frame, (smooth(plan["lean"], k), 0, 0), hip)
        feet = {}
        for part in LEGS:
            start, end = plan["steps"][0 if part == first_leg else 1]
            feet[part] = footstep(source["feet"][part], target["feet"][part], (k - start) / (end - start))
        rig.stand(frame, feet)
        frames.append(frame)
        times.append(gm.fmt_time(k * TICK))
    return {"animation_length": round((plan["ticks"] + HOLD_TICKS) * TICK, 4), "loop": False,
            "bones": gp.keyed(times, frames)}


# ----------------------------------------------------------------------------------------------------------------------
# Puxar o arco de perfil atrás do muro alto, e baixar (os argumentos de `gerar_parede.draw_frame`).

# O jogo começa a tocar no 5º tick do uso e o arco leva 20 para armar: a mão chega ao fim junto com o arco cheio.
DRAW = {
    "ticks": 16,
    "bow": [(0, 0), (5, 1.04), (7, 1)],                       # o arco desce à frente primeiro
    "nock": [(0, 0), (6, 1)],                                 # a outra mão desce até a corda, com o ombro
    "pull": [(6, 0), (8, 0.1), (14, 1.04), (16, 1)],          # a corda resiste no começo e cede
    "open": [(5, 0), (14, 1.04), (16, 1)],                    # o tronco abre um instante antes da mão: é ele que puxa
    "lean": [(0, 0), (4, 2), (9, 0)],
}
UNDRAW = {
    "ticks": 9,
    "bow": [(0, 1), (2, 1.05), (3, 1), (9, 0)],               # a corda solta empurra o arco, que depois baixa
    "nock": [(0, 1), (2, 0.94), (8, 0)],                      # a mão larga a corda e desce
    "pull": [(0, 1), (2, 1.12), (6, 0.6)],                    # e antes ainda recua um pouco
    "open": [(0, 1), (2, 1.08), (8, 0)],
    "lean": [(0, 0), (5, 1.5), (9, 0)],
}


def draw_clip(plan, left_handed, walking):
    frames, times = [], []
    for k in range(plan["ticks"] + HOLD_TICKS + 1):
        values = {name: smooth(points, k) for name, points in plan.items() if name != "ticks"}
        # O passo termina a transição no começo do ciclo, onde o laço seguinte começa.
        frames.append(gp.draw_frame(left_handed, walk_tick=k - plan["ticks"] if walking else None, **values))
        times.append(gm.fmt_time(k * TICK))
    return {"animation_length": round((plan["ticks"] + HOLD_TICKS) * TICK, 4), "loop": False,
            "bones": gp.keyed(times, frames)}


# ----------------------------------------------------------------------------------------------------------------------
# Entradas para barricada alta (laços)

# Derrapagem: o corpo freia de pé. O tronco vai um pouco para trás, uma perna firme à frente e a outra atrás, os braços
# abertos para o equilíbrio. Balança de leve a cada 0,1 s (a poeira).
SKID_LEAN = -6.0
SKID_DROP = 4.0
SKID_FRONT = -6.4                   # o pé que freia, à frente, e o de trás, com o joelho dobrado (z, px)
SKID_BACK = 2.6
SKID_ARM = (-32.0, 0.0, 26.0)       # braço direito: à frente e aberto (o esquerdo é o espelho)

# Corrida curta até a parede (V andando): tronco mais ereto que o `cover_dash`, passos largos.
RUN_TICKS = 8
RUN_LEAN = 24.0
RUN_DROP = 4.0
RUN_FRONT, RUN_BACK = -6.0, 6.5     # de onde a onde o pé pisa (z, px)
RUN_LIFT = 3.6                       # e quanto o calcanhar sobe atrás
RUN_ARM = 30.0
RUN_BOB = 0.6


def enter_wall_slide():
    times = ["0", "0.1", "0.2", "0.3", "0.4"]
    frames = []
    for wobble in (0.0, 1.0, 0.0, -1.0, 0.0):
        frame = rig.upper(lean=(SKID_LEAN + wobble, 0, 0), hip=(0, -SKID_DROP + 0.2 * wobble, 0),
                          right_arm=(SKID_ARM[0] + 3 * wobble, SKID_ARM[1], SKID_ARM[2]),
                          left_arm=(SKID_ARM[0] - 3 * wobble, SKID_ARM[1], -SKID_ARM[2]))
        rig.stand(frame, {"left_leg": (2.7, 0, SKID_FRONT), "right_leg": (-2.8, 0, SKID_BACK)})
        frames.append(frame)
    return {"animation_length": 0.4, "loop": True, "bones": gp.keyed(times, frames)}


def enter_wall_dash():
    steps = [k / 2 for k in range(RUN_TICKS * 2 + 1)]
    times = [gm.fmt_time(k * TICK) for k in steps]
    frames = []
    for k in steps:
        p = (k % RUN_TICKS) / RUN_TICKS
        phase = 2 * math.pi * p
        swing = RUN_ARM * math.sin(phase)           # cada braço com a perna do outro lado
        frame = rig.upper(lean=(RUN_LEAN, 0, 0), hip=(0, -RUN_DROP + RUN_BOB * math.cos(2 * phase), 0),
                          right_arm=(-swing, 0, 4), left_arm=(swing, 0, -4))
        rig.stand(frame, {part: (rig.side_of(part) * 2.2, *legs.run_foot(p + start, RUN_FRONT, RUN_BACK, RUN_LIFT))
                          for part, start in (("right_leg", 0.25), ("left_leg", 0.75))})
        frames.append(frame)
    return {"animation_length": round(RUN_TICKS * TICK, 4), "loop": True, "bones": gp.keyed(times, frames)}


# ----------------------------------------------------------------------------------------------------------------------

def build():
    """{nome: animação} de tudo que este script gera."""
    made = {"cover_enter_wall_slide": enter_wall_slide(), "cover_enter_wall_dash": enter_wall_dash()}
    walls = gp.build()
    wall_idle = {side: snapshot(walls[f"cover_wall_idle_{side}"]["bones"]) for side in ("left", "right")}
    corner = {(out, hand): snapshot(walls[f"cover_corner_aim_{out}{hand}"]["bones"])
              for out in ("outleft", "outright") for hand in ("", "_lh")}
    low_idle = {side: snapshot(walls[f"cover_low_idle_{side}"]["bones"]) for side in ("left", "right")}
    # A corrida termina na passada que já tem à frente o pé da frente da pose de chegada: o passo só continua.
    front_step = {"right": 0.2, "left": 0.0}
    slide = {side: from_json("cover_enter_slide") for side in front_step}
    dash = {side: from_json("cover_dash", time) for side, time in front_step.items()}
    wall_slide = {side: snapshot(made["cover_enter_wall_slide"]["bones"]) for side in front_step}
    wall_dash = {side: snapshot(made["cover_enter_wall_dash"]["bones"], (time + 0.3) % 0.4) for side, time in front_step.items()}

    for name, source in (("slide", slide), ("dash", dash)):
        for side in ("left", "right"):
            made[f"cover_trans_land_low_{name}_{side}"] = clip(source[side], low_idle[side], "land")
    for name, source in (("slide", wall_slide), ("dash", wall_dash)):
        for side in ("left", "right"):
            made[f"cover_trans_land_wall_{name}_{side}"] = clip(source[side], wall_idle[side], "land")
    for side in ("left", "right"):
        front = "left_leg" if side == "right" else "right_leg"   # subindo, o pé de baixo do quadril só sai quando há altura
        made[f"cover_trans_wall_to_crouch_{side}"] = clip(wall_idle[side], low_idle[side], "drop")
        made[f"cover_trans_crouch_to_wall_{side}"] = clip(low_idle[side], wall_idle[side], "rise", first=front)
        made[f"cover_trans_exit_wall_{side}"] = clip(wall_idle[side], NEUTRAL, "leave")
        made[f"cover_trans_exit_low_{side}"] = clip(low_idle[side], NEUTRAL, "leave", first=front)
        outer, inner = ("left_leg", "right_leg") if side == "right" else ("right_leg", "left_leg")
        for hand in ("", "_lh"):
            aim = from_json("cover_aim_idle" + hand)
            # O pé de fora abre o passo na subida; na descida é o da parede que volta primeiro.
            made[f"cover_trans_aim_rise_{side}{hand}"] = move(low_idle[side], aim, RISE, outer, bool(hand))
            made[f"cover_trans_aim_drop_{side}{hand}"] = move(aim, low_idle[side], DROP_AIM, inner, bool(hand))
    for name, plan in (("draw", DRAW), ("undraw", UNDRAW)):
        for gait, walking in (("idle", False), ("walk", True)):
            right, left = draw_clip(plan, False, walking), draw_clip(plan, True, walking)
            made[f"cover_trans_{name}_{gait}_right"] = right
            made[f"cover_trans_{name}_{gait}_lh_right"] = left
            made[f"cover_trans_{name}_{gait}_left"] = gp.mirrored(left)
            made[f"cover_trans_{name}_{gait}_lh_left"] = gp.mirrored(right)
    # Sair pela esquerda do corpo é o perfil `right`; o outro lado é o `left`.
    for out, side in (("outleft", "right"), ("outright", "left")):
        for hand in ("", "_lh"):
            made[f"cover_trans_corner_out_{out}{hand}"] = clip(wall_idle[side], corner[(out, hand)], "step", lag=1.0)
            made[f"cover_trans_corner_in_{out}{hand}"] = clip(corner[(out, hand)], wall_idle[side], "step", lag=1.0)
    return made


def main():
    made = build()
    for name, animation in made.items():
        gm.write_json(name, animation)
    print(len(made), "animações")
    for path in gm.DIR.glob("cover_trans_*.json"):  # nomes que deixaram de existir
        if path.stem not in made:
            path.unlink()
            print("removido", path.name)
    if "--bbmodel" in sys.argv:
        gm.write_bbmodel(made, lambda name: name.startswith(("cover_trans_", "cover_enter_wall_")))


if __name__ == "__main__":
    main()
