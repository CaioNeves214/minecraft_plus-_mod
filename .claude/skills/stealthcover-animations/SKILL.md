---
name: stealthcover-animations
description: Use when creating, editing, regenerating or wiring player animations in the stealthcover mod - Blockbench and its MCP, the PAL (Player Animation Library) layer in CoverAnimations, the cover_*.json files, gerar_mira.py and dividir_export.py, the bow draw and aim poses.
---

# Player animations (Blockbench + PAL)

Detail: [docs/arquitetura/animacoes-camera.md](../../../docs/arquitetura/animacoes-camera.md) (layer, aim, bow draw, files) and the authoring workflow in [docs/animacoes/README.md](../../../docs/animacoes/README.md).

- **Approved poses:** the user signed off the cover animations; change only what is asked (see memory `approved-cover-animations`).
- **Source of truth:** `docs/animacoes/stealthcover_player.bbmodel`. Export with PAL Bend's "Animations JSON" (not "PAL Emote"), split with `docs/animacoes/dividir_export.py` into `src/main/resources/assets/stealthcover/player_animations/cover_*.json`. The `cover_aim_*` poses are generated from the approved ones by `docs/animacoes/gerar_mira.py` (`--bbmodel` also writes them into the `.bbmodel`). The side-on poses, `cover_wall_*` (tall wall), `cover_draw_*` (tall wall, bow drawn with nowhere to aim) and `cover_low_*` (1 block, built from the approved `cover_idle`/`cover_walk`), come from `docs/animacoes/gerar_parede.py` the same way (idle, walk and corner aim; built on `rig.py`, checked with `python3 -B docs/animacoes/verificar_poses.py <pose names>` before generating). The `cover_trans_*` clips and `cover_enter_wall_*` entries come from `docs/animacoes/gerar_transicoes.py` (same `--bbmodel` flag); `CoverAnimations#transition` plays them between situations (keep its tick constants in step with the script's `CURVES`).
- **Legs:** never pose a leg by hand: give the feet to `rig.stand` (knees and ankles are solved). Hand-made originals live in `docs/animacoes/base/`. Run in order: `gerar_pernas.py`, `gerar_mira.py`, `gerar_parede.py`, `gerar_transicoes.py` (`--bbmodel`), then `verificar_poses.py` (all must pass).
- **Blockbench MCP** (`blockbench` in `.mcp.json`, HTTP `localhost:3000/bb-mcp`) exists only while Blockbench is open; "ECONNREFUSED" means it is closed. Inspect bones and keyframes as text first, screenshots only for finished curves. Blockbench renders only check the numeric conversion; real verification is in game.
- **Conventions:** torso bone is `torso` (`body` moves the whole player); every part carries its position; the head has no rotation keys (follows the camera). Rotation in the JSON is degrees, X and Y and position X negated from Blockbench editor coordinates.
- **PAL 1.1.6 gotchas:** one `ModifierLayer` per player (priority 42) in `client/CoverAnimations`; `AdjustmentModifier` takes only the single-argument `Function<String, Optional<PartModifier>>` (the BiFunction overload doesn't compile); `PartModifier(Vec3f rotation, Vec3f offset)` in radians; PAL itself draws no limb bending: the `bend` channel is drawn by `client/LimbBend` (elbows, knees, ankles).
- **Reload in game:** `./gradlew processResources` then F3+T. Debug log line `Cover animation for <player>: <name>`.
