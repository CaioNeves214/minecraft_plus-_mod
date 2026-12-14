---
name: @MODID@-textures
description: Use when adding, changing, moving or generating any texture or sprite (PNG, HUD icon, keycap, item/block/entity/particle texture) in the @MODID@ mod. Runs the art kit cycle sheet -> verify -> sheet -> inspector -> user -> promote.
---

# Textures and sprites

Final PNGs live **only** under `src/main/resources/assets/@MODID@/textures/<category>/` and get there **only** through `arte.py promover`. Never paint, copy or symlink a PNG into that folder by hand: C01 blocks any PNG without a sheet (ficha) or a `[[legado]]` entry. Art rules are in [arte/DIRECAO.md](../../../arte/DIRECAO.md); do not restate them here.

## Cycle

Run from the repo root; the kit is `tools/arte-kit/arte.py` (Python stdlib only).

1. **Read** `arte/DIRECAO.md`, the family palette in `arte/paletas/` and the profiles in `arte/arte.toml`. Ambiguous request, or missing colour: **stop and ask**; propose a ramp, never invent one.
2. **Sheet:** write `arte/fichas/<id>.toml` (template: `tools/arte-kit/modelos/ficha.toml`). The texture is text: symbols point at ramp tones.
3. **Verify:** `python3 -B tools/arte-kit/arte.py verificar <id>`. Fix every `B`. Same failure twice: rethink the drawing, on Opus high. Three times: stop and hand over to the user.
4. **Sheet for the eye:** `python3 -B tools/arte-kit/arte.py prancha <id>`; look at it. In game: `arte.py compilar <ficha> --rascunho`, then F3+T.
5. **Inspector:** `python3 -B tools/arte-kit/arte.py prancha <id> --cega`, then pass only that PNG path to the `arte-inspetor` agent. Never show it the answer key in `build/arte/gabaritos/`. Its verdict only warns.
6. **User:** show the sheet. The user approves palettes, the first piece of a family and any change to the direction; `arte.py aprovar` runs only after their explicit yes.
7. **Promote:** `python3 -B tools/arte-kit/arte.py promover <id>` (refuses any `B` and unapproved families). Then add user-facing text as lang keys.

Full check: `python3 -B tools/arte-kit/arte.py verificar --tudo` (Gradle `check` runs it too). Never edit `tools/arte-kit/`; change it in the kit repository and `git subtree pull`.

## Agents

- **The main session must also run on Opus at high effort** for texture work: it turns the request into the brief and carries the user's adjustments. On another model or effort, say so and ask the user to switch (`/model`, `/effort`) before starting.
- `arte-produtor` (**Opus, high effort**; never Sonnet) does 2D pieces from the sheet, without Blockbench unless the user asks.
- 3D models and animation: Opus.
- `arte-inspetor` (**Opus, high effort**) only reads the blind sheet. It never sees the request: fidelity to what was asked is checked by the main session and the user.
