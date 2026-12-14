---
name: stealthcover-textures
description: Use when adding, changing, moving or generating any texture or sprite (PNG, HUD icon, keycap, item/block/entity/particle texture) in the stealthcover mod. Runs the art kit cycle read direction -> sheet -> verify -> contact sheet -> inspector -> user -> promote.
---

# Textures and sprites

Final PNGs live **only** under `src/main/resources/assets/stealthcover/textures/<category>/` (`gui/`, `item/`, `block/`, `entity/`, `particle/`) and get there **only** through `arte.py promover`. Never paint, copy, move or symlink a PNG there by hand (NTFS has no symlinks; an AI art review reads that one folder): rule C01 blocks any PNG without a sheet (ficha) or a `[[legado]]` entry in `arte/arte.toml`. The art rules are in [arte/DIRECAO.md](../../../arte/DIRECAO.md) (normative, IDs per rule); do not restate them here. Plan and rationale: [docs/arte/PLANO.md](../../../docs/arte/PLANO.md).

## Cycle

Run from the repo root. The kit is `tools/arte-kit/arte.py` (Python stdlib only; use `python3 -B`).

1. **Read** `arte/DIRECAO.md`, the family palette in `arte/paletas/` and the profiles in `arte/arte.toml`. Ambiguous request, or a colour the palette lacks: **stop and ask**; propose a ramp, never invent one.
2. **Sheet:** write `arte/fichas/<id>.toml` (template `tools/arte-kit/modelos/ficha.toml`; path must match the `id`). The texture is text: each symbol points at a ramp tone. If Java draws it, fill `[desenho]` (integer scale, no free rotation; 16 pre-drawn directions for anything that turns).
3. **Verify:** `python3 -B tools/arte-kit/arte.py verificar <id>`. Fix every `B`. Same failure twice: escalate to Opus. Three times: stop and hand over to the user.
4. **Contact sheet:** `arte.py prancha <id>` and look at it. In game: `arte.py compilar <ficha> --rascunho`, then F3+T (draft resource pack in `run/resourcepacks/arte-rascunho`).
5. **Inspector:** `arte.py prancha <id> --cega`, then give the `arte-inspetor` agent only that PNG path. Never show it `build/arte/gabaritos/`. Its verdict only warns.
6. **User:** show the sheet. The user approves palettes, the first piece of a family and any change to the direction. Run `arte.py aprovar` only after their explicit yes.
7. **Promote:** `arte.py promover <id>` (refuses any `B` and unapproved families); it also writes the inventory row. Then add user-facing text as lang keys in `assets/stealthcover/lang/en_us.json` and `pt_br.json`.

Full check: `python3 -B tools/arte-kit/arte.py verificar --tudo`; Gradle `check` runs it (`verificarArte`). Hooks run it on every texture or model change. Never edit `tools/arte-kit/` here: change it in `~/projetos/mc-arte-kit`, then `git subtree pull`.

## Agents

- `arte-produtor` (Sonnet) makes 2D pieces from the sheet, **without Blockbench** unless the user asks.
- 3D models and animation: Opus; see `stealthcover-animations`.
- `arte-inspetor` (only `Read`) judges the blind sheet.

## Current placeholders

The keycaps (`gui/key_v`, `gui/key_blank`) and the enemy arrows (`gui/stealth_arrow*`, one sheet `arte/fichas/gui/stealth_arrow.toml`: 20×20 dart, 16 directions × 6 states, 96 PNGs) are redrawn through sheets; Java draws them at integer `SCALE`. The only `[[legado]]` PNG left is `gui/stealth_ring.png` (SHA-256 locked, reason "placeholder"); its generator `docs/texturas/gerar_indicador.py` (ring only) stays until it is redrawn. To replace it: delete its `[[legado]]` entry, make the sheet, get the approval, promote (changing `arte.toml` needs `arte.py aprovar config` again). A sheet whose piece turns needs all 16 `[[quadro]]` when the shading is not mirror-symmetric (the arrows are; `luz = "neutra"` with 3 bases only works for symmetric art). Palette `ui_vanilla` (ramps `cinza`, `alerta`, `perigo`, all vanilla colours) is approved.
