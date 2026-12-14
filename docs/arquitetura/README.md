# Architecture notes

Detail that used to live in CLAUDE.md, moved here so it is not loaded on every prompt. Each file is read on demand,
usually through the matching project skill in `.claude/skills/`.

| File | Covers | Skill |
| :--- | :--- | :--- |
| [cover.md](cover.md) | Etapas 0-2: state machine, server authority, payloads, hitbox, scanner, movement, keys, leaving cover | `stealthcover-cover` |
| [stealth.md](stealth.md) | Etapa 3: mob perception, `detectionLevel`, targeting | `stealthcover-stealth` |
| [animacoes-camera.md](animacoes-camera.md) | Etapa 4: animation layer, aim and bow draw, camera, reticle, cover indicator | `stealthcover-animations`, `stealthcover-camera-hud` |
| [laboratorio.md](laboratorio.md) | Etapa 5: test lab, hitbox sync check, server profile and its results | (none) |
| [ambiente.md](ambiente.md) | NixOS/JDK/NTFS details, dependencies, tooling, commands | (none; CLAUDE.md keeps the essentials) |

Related: [../animacoes/README.md](../animacoes/README.md) (Blockbench workflow), [../texturas/README.md](../texturas/README.md)
(texture inventory). The two design documents in the repo root remain the source of truth for scope and rules.
