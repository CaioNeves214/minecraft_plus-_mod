#!/usr/bin/env python3
"""Gera as poses de mira (`cover_peek_aim` e `cover_peek_aim_left`) a partir de `cover_peek.json`.

Corpo, pernas e cabeça são os do peek aprovado; só os braços mudam: estendidos para a frente, como o
arco levantado. Os valores dos braços são rotação (graus) no formato do JSON da PAL (X negativo = braço
para a frente, 0 = pendurado). O jogo soma a inclinação da cabeça por cima (ver CoverAnimations).

`_left` é a versão para quem tem o arco na mão esquerda: braços trocados e espelhados.

Uso: python3 docs/animacoes/gerar_mira.py
"""
import copy
import json
import pathlib

DIR = pathlib.Path(__file__).resolve().parents[2] / "src/main/resources/assets/stealthcover/player_animations"

# Braço do arco: estendido à frente. Braço da corda: à frente e cruzado para o centro.
BOW_ARM = [-90, -6, 0]
STRING_ARM = [-90, 28, 0]


def main():
    peek = json.loads((DIR / "cover_peek.json").read_text(encoding="utf-8"))
    base = peek["animations"]["cover_peek"]
    for name, bow, string in (("cover_peek_aim", "right_arm", "left_arm"),
                              ("cover_peek_aim_left", "left_arm", "right_arm")):
        mirror = name.endswith("_left")
        animation = copy.deepcopy(base)
        bones = animation["bones"]
        for bone, rotation in ((bow, BOW_ARM), (string, STRING_ARM)):
            x, y, z = rotation
            if mirror:
                y, z = -y, -z
            # Uma pose parada: um keyframe só; a posição respira como a do peek.
            bones[bone]["rotation"] = {"0": {"vector": [x, y, z]}}
        document = {"format_version": peek["format_version"], "animations": {name: animation}}
        text = json.dumps(document, indent=2)
        import re
        text = re.sub(r'\{\s*"vector": \[\s*([^\]{}]*?)\s*\]\s*\}',
                      lambda m: '{"vector": [' + ", ".join(v.strip() for v in m.group(1).split(",")) + "]}", text)
        (DIR / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
        print(name)


if __name__ == "__main__":
    main()
