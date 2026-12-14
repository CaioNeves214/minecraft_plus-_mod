# CLAUDE.md

NeoForge 1.21.1 mod `stealthcover` (package `io.github.caioneves214.stealthcover`): tactical stealth with a fluid cover system. Player state machine `NONE → SLIDING_TO_COVER → IN_COVER ⇄ PEEKING` plus `COVER_DASH`; mob perception by `detectionLevel` instead of vanilla line of sight, only in stealth (`StealthMode`: Shift or in cover), vanilla outside it; animations made in Blockbench and played with PAL (Player Animation Library). Two design documents (Portuguese) are the source of truth for scope and rules: [blueprint](stealth_cover_mod_blueprint_t_cnico_e_pipeline_de_agente.md) and [additional rules](regras_adicionais_para_claude_md_arquitetura_tokens_codebase_memory_mcp.md).

## Status

Etapas 0-3 (bootstrap, contracts, cover mechanics, mob perception) done. Etapa 4 (animations, camera, reticle, Shift cover indicator) done, including the body side-on to the wall, tall or low, facing the last way walked (render-only `CoverBodyLock`; only aiming follows the mouse), the corner step out (`CoverTrack.LEAN`) and its poses; aiming is the peek (no R key), and the direction ring of enemies in stealth (`SuspicionHud`: grey calm, yellow suspicious, red spotted; 20×20 dart in 16 pre-drawn directions from the art kit). Mob perception runs only in stealth (`StealthMode`); outside it mobs are vanilla. Etapa 5 (test lab, hitbox sync check, MSPT profile) done: the dev-only `lab/` package and its `/stealthcover lab` commands; the blueprint has no stage after it. Work is on `main`; remote `origin` is SSH (HTTPS has no credentials on this machine).

## Where the detail lives (load only when needed)

Detail is in [docs/arquitetura/](docs/arquitetura/README.md); project skills in `.claude/skills/` load it on demand. Invoke the skill (or read the doc) before working in that area:

| Working on | Skill | Doc |
| :--- | :--- | :--- |
| state machine, `CoverManager`, scanner, movement, keys, payloads, hitbox | `stealthcover-cover` | [cover.md](docs/arquitetura/cover.md) |
| mob perception, `StealthMode`, `VisionSensor`, `SuspicionTracker` | `stealthcover-stealth` | [stealth.md](docs/arquitetura/stealth.md) |
| player animations, Blockbench, PAL, `cover_*.json` | `stealthcover-animations` | [animacoes-camera.md](docs/arquitetura/animacoes-camera.md), [docs/animacoes/](docs/animacoes/README.md) |
| shoulder camera, reticle, cover indicator, enemy direction ring (`SuspicionHud`) | `stealthcover-camera-hud` | [animacoes-camera.md](docs/arquitetura/animacoes-camera.md) |
| any texture, sprite or 3D model (art kit `tools/arte-kit/`, config and sheets in `arte/`) | `stealthcover-textures` | [arte/DIRECAO.md](arte/DIRECAO.md), [docs/arte/PLANO.md](docs/arte/PLANO.md), [docs/texturas/](docs/texturas/README.md) |
| test lab, hitbox sync check, MSPT profiling (`lab/`, not in the jar) | (none) | [laboratorio.md](docs/arquitetura/laboratorio.md) |
| NixOS, JDK, NTFS, dependencies, tooling | (none) | [ambiente.md](docs/arquitetura/ambiente.md) |

## Environment essentials

- **NixOS.** JDK 21 exists only inside `nix-shell`: run every Gradle command through it. Add system dependencies to [shell.nix](shell.nix), never as downloaded binaries.
- **`/mnt/hd1t` is NTFS:** no symlinks, no `:` in filenames, git needs `core.fileMode=false` (already set), mark new executable scripts with `git update-index --chmod=+x <file>`. Keep the Gradle cache in `~/.gradle`.
- `runClient` uses the isolated `./run/`; never touch `~/.minecraft`, Prism or the 1 TB drive. Sodium, Lithium and FerriteCore are `localRuntime` only.
- Hooks (`.claude/settings.json`) and `codebase-memory-mcp` ([.mcp.json](.mcp.json), [.cbmignore](.cbmignore)) are configured. More in [ambiente.md](docs/arquitetura/ambiente.md).

## Commands

```bash
nix-shell --run './gradlew compileJava --console=plain --quiet 2>&1 | tail -n 35'   # compile check
nix-shell --run './gradlew build --console=plain 2>&1 | tail -n 35'                 # full build
nix-shell --run './gradlew runClient'                                                # test client (run in background, read run/logs/latest.log with awk/tail)
nix-shell --run './gradlew runGameTestServer --console=plain 2>&1 | tail -n 35'     # headless GameTests
nix-shell --run './gradlew test --console=plain 2>&1 | tail -n 35'                  # unit tests (bent limb vertices; also Gradle `check`)
python3 -B tools/arte-kit/arte.py verificar --tudo                                   # art rules (also Gradle `check`)
```

In game: F3+B hitboxes, F3+T reload assets, `/stealthcover state|info|suspicion` debug, `/stealthcover lab build|go|mobs|profile|hitbox|clear` test lab.

---

## Mandatory rules

1. **Models:** Sonnet is the default executor. Opus only for architecture stages (state machine, packets, Mixin structure) or complex bugs (hitbox desync, Mixin conflicts, network races), or after Sonnet fails twice on the same error. **Exception: textures and sprites are always drawn by Opus at high effort, never Sonnet** (user decision after a side-by-side test: quality and fidelity to the request are worth the extra tokens). If the model is wrong for the task, say so.
2. **Hook guardrails** (exit 2, don't work around them): the `Grep` tool; any Bash command containing `grep`, `rg`, `ag`, `ack` or `find` as a word (even in pipes or quoted strings); `Read`/`Glob` on paths containing `.gradle`, `build/decomp`, `build/tmp`, `net/minecraft`, `com/mojang`, `.cache`. Filter output with `awk`/`sed`/`tail`/`head`; locate code with `codebase-memory-mcp`; use Parchment/Mojmap names and docs instead of decompiled sources.
3. **Token economy:**
   - Index only `src/`, `docs/` and the build files; re-index (`index_repository`) after adding source trees.
   - Before changing `CoverState`, the hitbox code or the network packets, run `trace_path`/`detect_changes` to list every client and server dependent.
   - Use `Read` only after the MCP gave the exact location, and read only that range.
   - Never dump full Gradle logs: always `2>&1 | tail -n 35`. On a crash, extract only the `Caused by:` lines plus the first 15 stack lines inside the mod's package.
   - One functional unit per session: when it compiles, summarize it in 3 lines and ask the user to `/clear`.
   - Blockbench MCP: inspect bones and keyframes as text first; screenshots only for finished curves; it works only in Blockbench Desktop.
4. **Architecture:**
   - **Server authority:** the server owns the cover state, `EntityDimensions`/hitbox, edge-lock physics and `detectionLevel`. The client never changes the hitbox: it only sends intents, interpolates the camera and triggers animation layers.
   - **MSPT:** never scan blocks around the player every tick (scan on entry, edge transition or dash, then cache the wall). Never run the mob multi-point raycast every tick: every 3–5 ticks with early exits (distance → FOV cone → head/torso/feet raycast).
   - **Real geometry:** use `BlockState#getCollisionShape` to tell low cover from tall walls; never assume a full cube.
   - Start from the clean MDK; never fork big mods; Mojmap + ParchmentMC.
5. **Textures and sprites:** all of them live in `src/main/resources/assets/stealthcover/textures/<category>/`, nowhere else, and only get there through `tools/arte-kit/arte.py promover` (sheet in `arte/fichas/` → verify → contact sheet → user approval). Art rules are in [arte/DIRECAO.md](arte/DIRECAO.md); never invent colours, sizes or style. Use the `stealthcover-textures` skill when adding or changing one.

## Delivery contract (every task ends with exactly this)

1. **Files created or changed** (exact paths).
2. **Build result** (`BUILD SUCCESSFUL` or a short error summary).
3. **Next atomic step** (1 sentence naming what to test next).
