---
name: stealthcover-textures
description: Use when adding, changing, moving or generating any texture or sprite (PNG, HUD icon, keycap, item/block/entity/particle texture) in the stealthcover mod.
---

# Textures and sprites

Every texture or sprite lives under `src/main/resources/assets/stealthcover/textures/<category>/` (`gui/`, `item/`, `block/`, `entity/`, `particle/`) and **nowhere else** in the repo: an AI art-review agent will later restyle all of them, so they must be findable in one place. Never move them out, duplicate them or symlink them (NTFS; Minecraft only loads from there).

1. Put the PNG in the right category subfolder, lowercase name, no spaces or `:`.
2. **Art specs are not defined yet** (MVP phase; current textures are placeholders). Do not invent or enforce style rules, palettes or sizes; the user will set them later.
3. Add a row to the inventory in [docs/texturas/README.md](../../../docs/texturas/README.md) (file, size, where used, how generated) and run `python3 docs/texturas/verificar.py`; it must report 0 problems.
4. If a script generates it, keep the script in `docs/texturas/` (like `gerar_tecla.py`) and name it in the inventory row.
5. Add user-facing text as lang keys in `assets/stealthcover/lang/en_us.json` (and `pt_br.json`).
