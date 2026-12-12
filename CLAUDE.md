# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

**Etapa 0 (bootstrap) done:** a NeoForge 1.21.1 project built from the official **ModDevGradle** MDK (the blueprint named NeoGradle; MDG is NeoForge's current recommendation), [shell.nix](shell.nix), and a git repo. **Etapa 1 (contracts) done** on `feat/core-cover-stealth`:
- **State:** `cover/CoverState` holds the transition table and the hitbox for each state. `cover/PlayerCoverData` lives in a transient Data Attachment (`ModAttachments.COVER`, never saved).
- **Single writer:** `cover/CoverManager` is the only server-side writer. It validates the transition, stores it, calls `refreshDimensions()`, and syncs to self and trackers.
- **Payloads** (`network/`): C2S `CoverActionPayload` (intent only: TOGGLE_COVER, PEEK_START/END, DASH); S2C `CoverStateSyncPayload` (entity id, so remote players resize too) and `SuspicionSyncPayload`.
- **Hitbox:** applied through NeoForge's `EntityEvent.Size` in `cover/CoverEvents`, **not a Mixin**. Eye height is part of `EntityDimensions`, and the event fires on both sides on every `refreshDimensions()`, sneaking included.
- **Client:** `client/ClientPayloadHandler` is only reached through lambdas in `ModNetwork`, so a dedicated server never loads it.
- **Debug:** `/stealthcover state <state>` and `/stealthcover info` (op 2).

**Etapa 2 (cover mechanics) done:**
- **Geometry:** `cover/CoverScanner` reads real collision shapes (wall ≥0.9 high; low cover if under the 1.27 peek eye). It runs only on entry, dash and column change, and returns a `cover/CoverTrack` (line + edge-lock bounds) that is cached and synced. On entry (`findNearest`) the face in front of the view always wins over a closer one; faces beside it only count when none is in front, and one behind only when the player is already at it (≤1 block), so V never sends the player backwards to a wall they are not looking at.
- **Movement:** the client simulates it (`client/CoverClientMovement`, math in `cover/CoverMovementHandler`); the server decides every transition and corrects drift in `CoverManager#tick`.
- **Keys:** V cover (taking cover needs Shift held: the client doesn't send the intent without it and `CoverManager#enterCover` refuses without `isShiftKeyDown()`; leaving with V needs no Shift; holding Shift doesn't cancel the sprint on the server, so the slide entry still works), R peek (hold), G dash (only from a corner; follows the horizontal aim), B over-the-shoulder camera (see Etapa 4).
- **Leaving cover:** besides V, walking away from the wall leaves it (S facing the wall, W with the back to it; the input must point within ~26 degrees of straight away, so diagonals such as S+A don't leave). `client/CoverClientMovement` detects it on the rising edge of the press (a key already held on entry doesn't count) and sends the C2S intent `LEAVE_COVER`, which the server honours only in `IN_COVER` and which never enters cover, unlike `TOGGLE_COVER`.
- **Tests:** `gametest/CoverScannerGameTests`, template `data/stealthcover/structure/empty.nbt`.

**Etapa 3 (mob stealth perception) done:**
- **Who:** vanilla hostiles listed in the entity type tag `stealthcover:stealth_perception` (no custom `StealthMob` entity; brain-based mobs and endermen are left out).
- **Sensor:** `stealth/VisionSensor` runs every 4 ticks (range → 100° cone → `stealth/MultiPointRaycaster`). `stealth/SuspicionTracker` holds the per-player level and rates, in a transient attachment (`ModAttachments.SUSPICION`).
- **Targeting:** `stealth/StealthEvents` cancels `LivingChangeTargetEvent` until the level reaches 1.0; the mob stays engaged until it drains to 0. Being hit fills it at once. No Mixin.
- **Corner peek:** the hitbox doesn't lean; only the head raycast point moves past the corner (`CoverTrack#leanAlong`). Camera and animation must match it in Etapa 4.
- **Debug:** `/stealthcover suspicion` toggles a live action bar readout.
- **Tests:** `gametest/VisionGameTests`.

**Etapa 4 (animations + camera), animations and camera done:**
- **Layer:** `client/CoverAnimations` registers one `ModifierLayer` per player (priority 42) and, every client tick, picks the animation from the synced cover state (slide / peek / dash / in cover: idle or one of six steps, forward, back and four sideways ones, from the movement relative to the body), with a fade-in of 4 ticks and a fade-out of 6 (2 for the slide or run into cover, 6 to rise into the peek and back). Idle and step changes wait 3 ticks, which hides arrival drift. The client only reads the state, never changes it.
- **Aim over the cover:** while PEEKING with a `ProjectileWeaponItem` (bow, crossbow, any modded ranged weapon) in either hand, the layer plays `cover_aim_<gait>` instead of `cover_peek` (idle or one of the six steps; `_lh` when the weapon arm is the left one). The body is the approved peek raised 3 px as a whole (torso, head and arms together; raising only the arms detached the shoulders), arms stretched forward; the steps reuse the legs of the cover steps at half speed, with torso, head and arms steady. An `AdjustmentModifier` on the layer adds the head's pitch to the arms' X rotation (eased in and out over 6 ticks), so the weapon follows where the player looks. Generated from the approved animations by `docs/animacoes/gerar_mira.py` (`--bbmodel` also writes them into the `.bbmodel`).
- **Walking while peeking:** the player keeps strafing along the wall at half speed (`CoverMovementHandler.AIM_SPEED_SCALE`) while R is held. The server (`CoverManager#tickInCover`) drops the peek where it is no longer possible (a tall wall away from its corner, a blocked hitbox) and resumes it, while R is still held (`PlayerCoverData#peekHeld`), where it is possible again.
- **Cover indicator:** `client/CoverIndicator`. While Shift is held on the ground outside cover, it runs `CoverScanner.findNearest` every 3 ticks (the same call the server makes on V, so it shows what V will do) and draws one white outline (`RenderLevelStageEvent`, AFTER_TRANSLUCENT_BLOCKS) around the whole wall: a single box over the bounds of the collision shapes of every block in the track's extent (up to 2 high), so a stepped wall gets the box around its steps. The keycap (16 px, pixel-art V) and the label `hud.stealthcover.cover` ("Cover" / "Cobertura") are not fixed on the HUD: they hang just above the outline's top edge, projected from a world point on the wall face where the player's view ray crosses it (`AimReticle.project`, the same projection as the reticle), kept inside the screen. If the cover key is rebound, a blank keycap carries the key's name. Textures `assets/stealthcover/textures/gui/key_v.png` and `key_blank.png`, generated by `docs/texturas/gerar_tecla.py`. It only marks the wall V would take, not every barricade around.
- **Drawing the bow in cover:** while IN_COVER (no R needed), holding right mouse with a `ProjectileWeaponItem` keeps the normal cover animation (weapon arm low, bow pointing down) and only the string arm moves: `CoverAnimations` keeps a draw progress (`getTicksUsingItem()/DRAW_TICKS`, released over `RELEASE_TICKS`) and the layer's `AdjustmentModifier` adds `DRAW_DELTA_COVER` to the string arm (it crosses in front of the chest). Pressing R while drawing rises into the unchanged `cover_aim_*` pose (the delta eases to `DRAW_DELTA_AIM`, zero, with the aim weight; a crossed string arm looked wrong there); releasing the button relaxes the arm in 3 ticks. Arms are straight (PAL has no limb bend), so the pull is an approximation. No extra animation files.
- **Files:** `assets/stealthcover/player_animations/cover_*.json`, in PAL's own JSON format, exported from `docs/animacoes/stealthcover_player.bbmodel` (the source) and split with `docs/animacoes/dividir_export.py`. Parts are independent, so every part carries a position; the head has no rotation keys and follows the camera.
- **Library:** Player Animation Library (PAL, ZigyTheBird) 1.1.6, which replaced KosmX PlayerAnimator. Each switch builds a new `PlayerAnimationController` inside the player's `ModifierLayer`, so fades work as before;
- **Debug:** the log line `Cover animation for <player>: <name>` (debug level) shows each switch. Reload the JSONs in game with `./gradlew processResources` then F3+T.
- **Camera:** `client/ShoulderCamera`, a toggle on B (`key.stealthcover.shoulder_camera`). On: third-person back view, 3.0 blocks behind (2.6 in cover) and shifted 0.75 (0.9) to one shoulder; off: the vanilla camera, restored to the type it had before. F5 while on ends the mode. In cover the shoulder is the one away from the wall (picked from the wall normal against the view yaw, eased per tick). The distance uses NeoForge's `CalculateDetachedCameraDistanceEvent`; the sideways shift has no event, so `mixin/CameraMixin` (client-only, `stealthcover.mixins.json`, declared in `neoforge.mods.toml`) injects at the tail of `Camera#setup` and calls `ShoulderCamera#shifted`, which probes for blocks with eight rays like vanilla. Purely visual; not saved between sessions.
- **Auto camera:** entering cover (any state but NONE) switches the shoulder camera on by itself, and leaving cover switches it off again (back to the previous camera type). Pressing B or F5 by hand wins: the camera is then not changed by the cover until the next entry.
- **Reticle:** `client/AimReticle` (GUI layer above all, `RegisterGuiLayersEvent`) draws the vanilla crosshair sprite while the shoulder camera is on, because vanilla draws none in third person. It marks where the player's own aim ray (eye, view direction; block ray 128 blocks plus an entity ray) lands, projected through the camera (look/left/up vectors + the FOV from `ViewportEvent.ComputeFov`), so it is not at the screen centre: the camera sits 0.75 beside the aim. Arrow drop is not compensated.
- **Known limit:** with the back to the wall there is no room behind the player, so the camera is pushed against the head, as in vanilla F5.
- **Still open:** the visual lean of a corner peek, which should match `CoverTrack#leanAlong` (the camera does not follow it yet). The suspicion HUD was tried and removed at the user's request.

Next: the corner-peek lean (rest of Etapa 4), then Etapa 5. Two design documents (in Portuguese) are the source of truth:

- [stealth_cover_mod_blueprint_t_cnico_e_pipeline_de_agente.md](stealth_cover_mod_blueprint_t_cnico_e_pipeline_de_agente.md): MVP scope, dependencies, mappings, Blockbench MCP options, NixOS environment, staged pipeline (Etapas 0–5).
- [regras_adicionais_para_claude_md_arquitetura_tokens_codebase_memory_mcp.md](regras_adicionais_para_claude_md_arquitetura_tokens_codebase_memory_mcp.md): the rules in the **Mandatory rules** section below come from this file.

Decided: **NeoForge 1.21.1** (`neo_version` in `gradle.properties`), modid `stealthcover`, base package **`io.github.caioneves214.stealthcover`**. Dependency versions live in `gradle.properties`:
- PAL comes from `repo.redlance.org/public` as `PlayerAnimationLibNeo`, with its separate `Core` module excluded (the Neo jar already has those classes, and Core clashes with Minecraft's gson/slf4j). Mod id `player_animation_library`, declared `side="CLIENT"` in [neoforge.mods.toml](src/main/templates/META-INF/neoforge.mods.toml), the template Gradle expands from `gradle.properties`.
- Sodium, Lithium and FerriteCore come from the Modrinth Maven as `localRuntime`. That is the MDK's equivalent of the rules' `runtimeOnly`: present in `runClient`, never published.

Already configured: the guardrail hooks in [.claude/settings.json](.claude/settings.json), and `codebase-memory-mcp` v0.12.1 (installed in the user's nix profile and registered in [.mcp.json](.mcp.json), confined by `CBM_ALLOWED_ROOT` to this directory), with [.cbmignore](.cbmignore) limiting the index.

Environment: **NixOS** (nixpkgs 25.05: X11 libs are `xorg.libX11` etc.).
- **JDK 21 exists only inside `nix-shell`.** Run every Gradle command through it. `org.gradle.java.installations.auto-download=false` stops foojay from fetching a generic dynamic JDK. Add new system dependencies to [shell.nix](shell.nix), never as downloaded binaries. It also exports the LWJGL native libs on `LD_LIBRARY_PATH` for `runClient`.
- **The project drive `/mnt/hd1t` is NTFS (`fuseblk`)**, owned by root with every file at mode 777:
  - git needs `core.fileMode=false` (already set in the repo config). New executable scripts must be marked with `git update-index --chmod=+x <file>`, as was done for `gradlew`;
  - the `safe.directory` exception for this folder lives in the user's home-manager config (`~/nixos-config/home/git.nix`). The global git config is read-only;
  - avoid symlinks and `:` in filenames.
- The Gradle cache stays in `~/.gradle` (ext4 root, ~50 GB free); don't move it to the NTFS drive.
- **Animation tooling:** Blockbench 5.1.6 (from nixos-unstable, declared in `~/nixos-config/home/dev.nix`) with the plugins MCP (`jasonjgardner/blockbench-mcp-plugin` v1.10.1, loaded from `~/.local/share/blockbench-plugins/mcp.js`, `risky_eval` off) and PAL Bend Player Tools. The `blockbench` MCP server in [.mcp.json](.mcp.json) is HTTP on `localhost:3000/bb-mcp` and only exists while Blockbench is open. Workflow, rig and references: [docs/animacoes/README.md](docs/animacoes/README.md). Export with PAL Bend's "Animations JSON" (not "PAL Emote", which loses data).

## What is being built

A Minecraft 1.21.1 Java mod with tactical stealth and a fluid cover system:

- **Player state machine** `CoverState`: `NONE → SLIDING_TO_COVER → IN_COVER ⇄ PEEKING`, plus `COVER_DASH` (a crouched run to another cover ≤7 blocks away, also used to walk into the first one). Entry (V) depends on the server's sprint flag: sprinting → `SLIDING_TO_COVER`; otherwise `COVER_DASH`, or straight to `IN_COVER` when already at the wall. The hitbox height is ~1.0f in `IN_COVER`/`COVER_DASH`, ~1.5f in `PEEKING` and 1.8f in `NONE`.
- **Mob perception** replaces vanilla line of sight with `detectionLevel` (0→1). It is filled by: 0 visible points → decay of −0.02f/tick; 1 point → slow, scaled by light (0.3 dark to 1.0 full); 2–3 points → fast. `setTarget` is called only at 1.0.
- **Animations** are made in Blockbench (via the Blockbench MCP) and played with Player Animation Library (PAL) `ModifierLayer`s. The torso bone is named `torso` (`body` moves the whole player). The JSONs go in `src/main/resources/assets/<modid>/player_animations/`.

Planned packages under `io.github.caioneves214.stealthcover`: `cover` (state, player data, `CoverScanner`, `CoverMovementHandler`), `stealth` (`VisionSensor`, `MultiPointRaycaster`, `SuspicionTracker`), `network` (C2S intents, S2C state/suspicion sync), `mixin` (only where no NeoForge event exists, e.g. the camera offset; the hitbox needs none), `command` (debug), `client` (animation layers, keybinds, suspicion HUD).

## Commands

Run everything inside the nix dev shell (`nix-shell`, or wrap one command as `nix-shell --run '...'`):

```bash
nix-shell --run './gradlew compileJava --console=plain --quiet 2>&1 | tail -n 35'   # standard compile check
nix-shell --run './gradlew build --console=plain 2>&1 | tail -n 35'                 # full build (jar in build/libs/)
nix-shell --run './gradlew runClient'                                                # test client in the isolated ./run/ dir
nix-shell --run './gradlew runGameTestServer --console=plain 2>&1 | tail -n 35'     # headless GameTests (namespace stealthcover)
```

`runClient` streams a lot of log output. Run it in the background and read `run/logs/latest.log` with `awk`/`tail` instead of loading the stream into context. Other MDG run configs: `runServer` (`--nogui`) and `runData` (datagen into `src/generated/resources`).

In game: `F3+B` shows hitboxes, `F3+T` reloads assets (animations), and `/debug` or the Spark profiler shows MSPT.

---

## Mandatory rules

### 1. Model delegation

Sonnet is the default executor (~85% of the work). Opus is only for architecture or for unblocking; it drains the Pro quota much faster.

| Task | Model |
| :--- | :--- |
| Initial architecture and contracts (`PlayerCoverState` state machine, C2S/S2C packets, Mixin structure) | **Opus** |
| Pure logic (FOV cone, dot product, multi-point raycast with early exit, strafe, edge lock) | **Sonnet** |
| Blockbench MCP and animations (bones, JSON keyframes, PlayerAnimationLib wiring) | **Sonnet** |
| Camera and HUD (over-the-shoulder, easing, suspicion indicator) | **Sonnet** |
| Complex bugs (client/server hitbox desync, Mixin conflicts with Sodium/Lithium, network races) | **Opus** |
| Post-MVP refactor and cleanup (constants, MSPT review) | **Sonnet** |

Switch to `/model opus` only when starting an architectural stage, or when Sonnet fails **2 times in a row** on the same compile or runtime error. If the current model is wrong for the task at hand, say so to the user.

### 2. Hook guardrails (active in `.claude/settings.json`)

The `PreToolUse` hooks block these, with exit 2:
- the `Grep` tool;
- any Bash command containing `grep`, `rg`, `ag`, `ack` or `find` as a word, **including in pipes** (`| grep`) and inside quoted strings;
- `Read`/`Glob` on paths containing `.gradle`, `build/decomp`, `build/tmp`, `net/minecraft`, `com/mojang` or `.cache`.

Don't try to get around them. To filter output in Bash, use `awk`/`sed`/`tail`/`head`, e.g. `awk '/Caused by:/'` instead of `grep`. To locate code, use `codebase-memory-mcp`. For vanilla APIs, rely on Parchment/Mojmap names and the docs rather than reading decompiled sources.

### 3. Token economy and `codebase-memory-mcp`

1. **Indexing scope:** only `src/`, `docs/` and the mod's build files (`build.gradle`, `settings.gradle`, `gradle.properties`, `neoforge.mods.toml` / `fabric.mod.json` inside `src/`). [.cbmignore](.cbmignore) enforces this. Never index decompiled vanilla code or `.gradle/`. Index or re-index with `index_repository` on this repo's absolute path (or from the shell: `codebase-memory-mcp cli index_repository --repo-path "$PWD"`). Re-index after adding new source trees.
2. **Query before editing:** before changing `PlayerCoverState`, the hitbox Mixins or the network packets, run an impact analysis on the graph (`trace_path`, the rules doc's `trace_call_path`, and `detect_changes`) to list every client and server dependent.
3. Use `Read` only after the MCP has given the exact location (`search_code` / `search_graph` / `get_code_snippet` / `get_file_outline`), and read only that range.
4. **Terminal output:** never dump full Gradle logs into context. Always use `2>&1 | tail -n 35`. On a Mixin or runtime crash, extract only the `Caused by:` lines plus the first 15 stack lines inside the mod's package.
5. **Session hygiene:** one functional unit per session (e.g. only the mob raycast, or only wall strafe). When it compiles, summarize it in 3 lines and ask the user to `/clear` before the next task.
6. **Blockbench MCP:** inspect bones and keyframes as JSON/text first. Request a screenshot only after an animation's full curve is done. The MCP works only in Blockbench Desktop.

### 4. Architecture and performance

1. **Server authority:** the server owns the official state (`NONE`, `SLIDING_TO_COVER`, `IN_COVER`, `PEEKING`, `COVER_DASH`), `EntityDimensions`/hitbox, edge-lock physics and mob `detectionLevel`. **The client never changes the hitbox on its own.** It only sends intent inputs, interpolates the 3rd-person camera and triggers PlayerAnimationLib layers.
2. **MSPT budget:**
   - Never scan blocks around the player every tick. Scan only on cover entry, edge transition or cover-to-cover dash, then cache the current wall's normal and bounds.
   - Never run the mob multi-point raycast every tick (20 Hz). Run it every **3–5 ticks**, with an early exit in this order: (1) max view distance, (2) FOV cone (dot product with `getViewVector`), (3) multi-point raycast (head → torso → feet).
3. **Real barricade geometry:** use `BlockState#getCollisionShape` (`VoxelShape`) to tell low barricades (top `PEEKING` allowed) from tall walls (only side `PEEKING` at corners). Never assume a full 1×1×1 cube.
4. Start from the clean MDK or example-mod template; never fork big mods. Use Mojmap + ParchmentMC mappings. Sodium, Lithium and FerriteCore go in `runtimeOnly` only. `runClient` uses `./run/`: never touch the user's real Minecraft install (`~/.minecraft`, Prism, the 1 TB drive).

### 5. Delivery contract (every task ends with exactly this)

1. **Files created or changed** (exact paths).
2. **Build result** (`BUILD SUCCESSFUL` or a short error summary).
3. **Next atomic step** (1 sentence naming what to test next).

### 6. Textures and sprites (one folder, for later art review)

Every texture or sprite the mod uses lives under `src/main/resources/assets/stealthcover/textures/<category>/` (`gui/`, `item/`, `block/`, `entity/`, `particle/`), and nowhere else in the repo: an AI art-review agent will later restyle all of them, so they must be findable in one place. Never move them out, duplicate them or symlink them. Rules for any new texture:
1. Put it in the right category subfolder, as a PNG with a lowercase name (no spaces or `:`). The art specs and style rules are not defined yet (MVP phase: current textures are placeholders); do not invent or enforce any, they will be set later for the review agent.
2. Add a row to the inventory in [docs/texturas/README.md](docs/texturas/README.md) (file, size, where it is used, how it is generated) and run `python3 docs/texturas/verificar.py`; it must report 0 problems.
3. If a script generates it, keep the script in `docs/texturas/` (as `gerar_tecla.py`) and say so in the inventory row.
