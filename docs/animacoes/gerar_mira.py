#!/usr/bin/env python3
"""Gera as poses de mira por cima do muro (`cover_aim_*`) a partir das animações aprovadas.

Parado (`cover_aim_idle`): o corpo do peek (`cover_peek.json`) levantado `RAISE` px, braços estendidos para
a frente. Andando (`cover_aim_walk`, `_walk_back`, `_strafe_left`, ...): as pernas dos passos de
`cover_walk*.json` na metade da velocidade (o jogador anda `AIM_SPEED_SCALE` vezes mais devagar mirando) e
o tronco, a cabeça e os braços firmes na pose de mira. O sufixo `_lh` é a versão para o arco na mão esquerda
(braços trocados e espelhados). O jogo soma a inclinação da cabeça aos braços (ver CoverAnimations).

Escreve os JSONs do mod e, com `--bbmodel`, as mesmas animações em `stealthcover_player.bbmodel`
(convertendo para as coordenadas do editor: rotação X e Y e posição X invertidas).

Uso: python3 docs/animacoes/gerar_mira.py [--bbmodel]
"""
import copy
import json
import pathlib
import re
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIR = ROOT / "src/main/resources/assets/stealthcover/player_animations"
BBMODEL = ROOT / "docs/animacoes/stealthcover_player.bbmodel"

# Braço do arco: estendido à frente. Braço da corda: à frente e cruzado para o centro. Graus, formato PAL.
BOW_ARM = [-90, -6, 0]
STRING_ARM = [-90, 28, 0]
# Quanto o corpo todo (tronco, cabeça e braços juntos) sobe em relação ao peek, em pixels. Só os braços
# subirem separava o ombro do tronco; subir tudo mantém o corpo coerente e põe a mão acima de um muro de 1 bloco.
RAISE = 3.0
# Velocidade de andar mirando em relação a andar agachado (igual a CoverMovementHandler.AIM_SPEED_SCALE).
AIM_SPEED_SCALE = 0.5

# nome do passo -> animação de passo de onde vêm as pernas (None = parado, usa as pernas do peek)
GAITS = {
    "idle": None,
    "walk": "cover_walk",
    "walk_back": "cover_walk_back",
    "strafe_left": "cover_strafe_left",
    "strafe_right": "cover_strafe_right",
    "strafe_back_left": "cover_strafe_back_left",
    "strafe_back_right": "cover_strafe_back_right",
}
VECTOR = re.compile(r'\{\s*"vector": \[\s*([^\]{}]*?)\s*\]\s*\}')


def load(name):
    document = json.loads((DIR / f"{name}.json").read_text(encoding="utf-8"))
    return document, document["animations"][name]


def raised(position_keys):
    out = copy.deepcopy(position_keys)
    for key in out.values():
        key["vector"][1] = round(key["vector"][1] + RAISE, 2)
    return out


def build(peek, gait_source, left_handed):
    """Os `bones` de uma animação de mira."""
    bones = {}
    idle = gait_source is None
    # Tronco e cabeça: os do peek, mais altos. Parado mantém a respiração do peek; andando fica firme.
    for bone in ("torso", "head"):
        channels = copy.deepcopy(peek["bones"][bone])
        if not idle:
            channels = {c: {"0": keys["0"]} for c, keys in channels.items()}
        channels["position"] = raised(channels["position"])
        bones[bone] = channels
    # Braços: pose de mira, na posição do tronco.
    bow, string = ("left_arm", "right_arm") if left_handed else ("right_arm", "left_arm")
    for bone, rotation in ((bow, BOW_ARM), (string, STRING_ARM)):
        x, y, z = rotation
        if left_handed:
            y, z = -y, -z
        position = peek["bones"][bone]["position"]
        if not idle:
            position = {"0": position["0"]}
        bones[bone] = {"rotation": {"0": {"vector": [x, y, z]}}, "position": raised(position)}
    # Pernas: as do peek, ou o ciclo de passo mais lento.
    for bone in ("right_leg", "left_leg"):
        if idle:
            bones[bone] = copy.deepcopy(peek["bones"][bone])
        else:
            scaled = {}
            for channel, keys in gait_source["bones"][bone].items():
                scaled[channel] = {fmt_time(float(t) / AIM_SPEED_SCALE): copy.deepcopy(v) for t, v in keys.items()}
            bones[bone] = scaled
    return bones


def fmt_time(t):
    return f"{round(t, 4):g}"


def write_json(name, animation):
    document = {"format_version": "1.8.0", "animations": {name: animation}}
    text = VECTOR.sub(lambda m: '{"vector": [' + ", ".join(v.strip() for v in m.group(1).split(",")) + "]}",
                      json.dumps(document, indent=2))
    (DIR / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")


def to_bbmodel(name, animation, group_ids):
    animators = {}
    for bone, channels in animation["bones"].items():
        keyframes, elbow = [], []
        for channel, keys in channels.items():
            for time, value in sorted(keys.items(), key=lambda kv: float(kv[0])):
                x, y, z = value["vector"]
                x, y = (-x, -y) if channel != "position" else (-x, y)
                (elbow if channel == "bend" else keyframes).append({
                    "channel": "rotation" if channel == "bend" else channel,
                    "data_points": [{"x": num(x), "y": num(y), "z": num(z)}],
                    "uuid": str(uuid.uuid4()),
                    "time": float(time),
                    "color": -1,
                    "interpolation": "linear",
                })
        animators[group_ids[bone]] = {"name": bone, "type": "bone", "keyframes": keyframes}
        if elbow:  # o cotovelo é um grupo próprio no modelo
            animators[group_ids[bone + "_bend"]] = {"name": bone + "_bend", "type": "bone", "keyframes": elbow}
    return {"uuid": str(uuid.uuid4()), "name": name, "loop": "loop" if animation.get("loop", True) else "once", "override": False,
            "length": animation["animation_length"], "snapping": 20, "selected": False, "animators": animators}


def num(value):
    value = round(value + 0.0, 2)
    return "0" if value == 0 else str(value)


def main():
    _, peek = load("cover_peek")
    sources = {gait: (load(src)[1] if src else None) for gait, src in GAITS.items()}
    made = {}
    for gait, source in sources.items():
        for left_handed in (False, True):
            name = f"cover_aim_{gait}" + ("_lh" if left_handed else "")
            length = peek["animation_length"] if source is None else round(source["animation_length"] / AIM_SPEED_SCALE, 4)
            animation = {"animation_length": length, "loop": True, "bones": build(peek, source, left_handed)}
            write_json(name, animation)
            made[name] = animation
            print(name)
    for old in DIR.glob("cover_peek_aim*.json"):
        old.unlink()
        print("removido", old.name)
    if "--bbmodel" in sys.argv:
        bb = json.loads(BBMODEL.read_text(encoding="utf-8"))
        group_ids = {g["name"]: g["uuid"] for g in bb["groups"]}
        bb["animations"] = [a for a in bb["animations"] if not a["name"].startswith(("cover_aim_", "cover_peek_aim"))]
        bb["animations"] += [to_bbmodel(n, a, group_ids) for n, a in made.items()]
        BBMODEL.write_text(json.dumps(bb, indent=1, separators=(",", ": "), ensure_ascii=False),
                           encoding="utf-8", newline="\n")
        print("bbmodel atualizado")


if __name__ == "__main__":
    main()
