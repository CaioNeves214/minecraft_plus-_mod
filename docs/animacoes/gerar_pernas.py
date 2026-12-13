#!/usr/bin/env python3
"""Refaz com JOELHOS as pernas das animações feitas à mão: o agachado livre e seus passos, a espiada, a corrida e o deslize.

A fonte são os originais aprovados, de perna reta, em `docs/animacoes/base/`: deles vêm tronco, cabeça, braços e o caminho
dos pés. Aqui o quadril volta para o tronco, o pé fica plantado e o joelho se resolve entre os dois (`rig.plant`).
- Agachado: um agachamento de verdade, pés à frente do quadril, coxas quase deitadas e canelas quase em pé.
- Passos agachados: o corpo sobe `GAIT_RISE` px e se inclina mais, para as pernas terem curso.
- Corrida e deslize: pernas novas (`run_foot`; no deslize, uma perna esticada e a outra dobrada).

É o PRIMEIRO da fila: gerar_pernas, gerar_mira, gerar_parede, gerar_transicoes (cada um lê o que o anterior escreveu).

Uso: python3 docs/animacoes/gerar_pernas.py [--bbmodel]
"""
import json
import math
import pathlib

import gerar_mira as gm
import rig
import verificar_poses as vp

BASE = pathlib.Path(__file__).resolve().parent / "base"
TICK = 0.05

# --- agachado livre (pés por perna: x, z) ---
SQUAT_RISE, SQUAT_LEAN = 0.7, 2.0          # o quadril um pouco mais alto (px) e o tronco mais inclinado (graus)
SQUAT_FEET = {"right_leg": (-2.9, 0, -3.4), "left_leg": (3.0, 0, -5.0)}
GAIT_RISE, GAIT_LEAN = 2.6, 10.0
STRIDE = 0.09 * 6 * rig.PX_PER_BLOCK       # px que o pé de apoio recua em meio ciclo (CoverMovementHandler.STRAFE_SPEED)
STRIDE_CENTRE, GAIT_LIFT = -1.45, 2.4
GAIT_TICKS = 10                            # agachado, o passo reto é mais curto e rápido: a perna tem menos curso
GAIT_SHIFT = -2.4                          # os passos inteiros, mais à frente (px)
STRAFE_SHIFT = -2.4                        # os de lado, que cruzam os pés
# --- espiada (no meio do caminho entre agachado e de pé) ---
PEEK_FEET = {"right_leg": (-2.9, 0, -3.4), "left_leg": (3.0, 0, -1.4)}
# --- corrida (`cover_dash`) ---
DASH_FRONT, DASH_BACK, DASH_LIFT = -3.6, 6.8, 4.0
# --- deslize ---
SLIDE_OUT = (-2.1, 0.0, -12.0)             # a perna esticada, quase rente ao chão
SLIDE_TUCKED = (2.7, 0, -7.2)              # e a dobrada, que freia

GAITS = ("walk", "walk_back", "strafe_left", "strafe_right", "strafe_back_left", "strafe_back_right")


def base(name):
    return json.loads((BASE / f"{name}.json").read_text(encoding="utf-8"))["animations"][name]


def pose_at(animation, time):
    """{parte: {canal: valor}} de uma animação num instante."""
    return {part: {channel: list(vp.sample(keys, time)) for channel, keys in channels.items()}
            for part, channels in animation["bones"].items()}


def base_feet(name, time, stride=1.0):
    """Onde os pés da animação original pisam (x, altura da sola, z); rente ao chão vira chão.

    Nos passos retos o pé de apoio original recua menos do que o jogador anda; aqui, o mesmo tanto (não patina). `stride` encurta o passo, para uma
    animação que leva esse tanto do tempo da original."""
    if name in ("cover_walk", "cover_walk_back"):
        p = time / 0.6 if name == "cover_walk" else 1 - time / 0.6
        from gerar_parede import swing
        feet = {}
        for part, start in (("right_leg", 0.5), ("left_leg", 0.0)):
            phase = (p + start) % 1
            if phase < 0.5:
                y, z = 0.0, stride * STRIDE * (phase / 0.5 - 0.5)
            else:
                u = (phase - 0.5) / 0.5
                y, z = GAIT_LIFT * math.sin(math.pi * u), stride * STRIDE / 2 * swing(u)
            feet[part] = (rig.side_of(part) * 2.9, y, STRIDE_CENTRE + z)
        return feet
    frame = pose_at(base(name), time)
    feet = {}
    for part in rig.LEGS:
        x, y, z = rig.foot_of(part, frame[part])
        feet[part] = (x, max(0.0, y if y > 0.7 else 0.0), z)
    return feet


def run_foot(phase, front, back, lift):
    """(altura, z) de um pé correndo: na primeira metade do ciclo pisa e recua; na segunda o calcanhar sobe e ele volta."""
    phase %= 1
    if phase < 0.5:
        return 0.0, front + (back - front) * phase / 0.5
    u = (phase - 0.5) / 0.5
    return lift * math.sin(math.pi * u ** 0.8), back + (front - back) * (1 - math.cos(math.pi * u)) / 2


def remade(name, step, upper, feet, length=None):
    """A animação original com outro corpo (`upper(pose, tempo)`) e os pés de `feet(tempo)`, um quadro a cada `step` s."""
    source = base(name)
    full = source["animation_length"]
    length = length or full
    times = [k * step for k in range(round(length / step) + 1)]
    frames = [rig.stand(upper(pose_at(source, t * full / length)), feet(t * full / length % full)) for t in times]
    import gerar_parede as gp
    return {"animation_length": length, "loop": True,
            "bones": gp.keyed([gm.fmt_time(t) for t in times], frames)}


def build():
    made = {
        "cover_idle": remade("cover_idle", 0.25, lambda f: rig.lower(f, (0, SQUAT_RISE, 0), SQUAT_LEAN), lambda t: SQUAT_FEET),
        "cover_peek": remade("cover_peek", 0.25, lambda f: f, lambda t: PEEK_FEET),
        "cover_enter_slide": remade("cover_enter_slide", 0.05, lambda f: f,
                                    lambda t: {"right_leg": SLIDE_OUT, "left_leg": SLIDE_TUCKED}),
    }
    for gait in GAITS:
        name = f"cover_{gait}"

        straight = gait in ("walk", "walk_back")
        stride = GAIT_TICKS / 12 if straight else 1.0

        def feet(t, name=name, stride=stride):
            return {part: (x, y, z + (GAIT_SHIFT if stride < 1 else STRAFE_SHIFT)) for part, (x, y, z) in base_feet(name, t, stride).items()}

        made[name] = remade(name, TICK, lambda f: rig.lower(f, (0, GAIT_RISE, 0), GAIT_LEAN), feet,
                            GAIT_TICKS * TICK if straight else None)

    def dash(t):
        p = t / 0.4
        return {part: (rig.side_of(part) * 2.2, *run_foot(p + start, DASH_FRONT, DASH_BACK, DASH_LIFT))
                for part, start in (("right_leg", 0.0), ("left_leg", 0.5))}

    made["cover_dash"] = remade("cover_dash", TICK / 2, lambda f: f, dash)
    return made


def main():
    import sys
    made = build()
    for name, animation in made.items():
        gm.write_json(name, animation)
    print(len(made), "animações")
    if "--bbmodel" in sys.argv:
        gm.write_bbmodel(made, lambda name: name in made)


if __name__ == "__main__":
    main()
