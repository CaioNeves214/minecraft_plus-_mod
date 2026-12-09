#!/usr/bin/env python3
"""Divide o export "Animations JSON" do PAL Bend em um arquivo por animação no mod.

Uso: python3 docs/animacoes/dividir_export.py <export.json>
"""
import json
import pathlib
import re
import sys

OUT = pathlib.Path(__file__).resolve().parents[2] / "src/main/resources/assets/stealthcover/player_animations"
# Mantém cada keyframe numa linha: {"vector": [x, y, z]}
VECTOR = re.compile(r'\{\s*"vector": \[\s*([^\]{}]*?)\s*\]\s*\}')


def main(source):
    export = json.loads(pathlib.Path(source).read_text(encoding="utf-8"))
    for name, animation in export["animations"].items():
        document = {"format_version": export["format_version"], "animations": {name: animation}}
        text = VECTOR.sub(
            lambda m: '{"vector": [' + ", ".join(v.strip() for v in m.group(1).split(",")) + "]}",
            json.dumps(document, indent=2),
        )
        (OUT / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
        print(name)


if __name__ == "__main__":
    main(sys.argv[1])
