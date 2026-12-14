# Environment, dependencies and commands

Detail moved out of CLAUDE.md (the few rules that apply to every task stay there).

Decided: **NeoForge 1.21.1** (`neo_version` in `gradle.properties`), modid `stealthcover`, base package **`io.github.caioneves214.stealthcover`**. Dependency versions live in `gradle.properties`:
- PAL comes from `repo.redlance.org/public` as `PlayerAnimationLibNeo`, with its separate `Core` module excluded (the Neo jar already has those classes, and Core clashes with Minecraft's gson/slf4j). Mod id `player_animation_library`, declared `side="CLIENT"` in [neoforge.mods.toml](src/main/templates/META-INF/neoforge.mods.toml), the template Gradle expands from `gradle.properties`.
- Sodium, Lithium and FerriteCore come from the Modrinth Maven as `localRuntime`. That is the MDK's equivalent of the rules' `runtimeOnly`: present in `runClient`, never published.

Already configured: the guardrail hooks in [.claude/settings.json](.claude/settings.json), and `codebase-memory-mcp` v0.12.1 (installed in the user's nix profile and registered in [.mcp.json](.mcp.json), confined by `CBM_ALLOWED_ROOT` to this directory), with [.cbmignore](.cbmignore) limiting the index.

Art hooks (`arte.py hook pre|pos|parar`, shell form with quotes, 20 s timeout) sit beside the guardrails: `pre` denies/asks for the Blockbench MCP tools listed in `arte/arte.toml` `[mcp]` and asks before `arte.py aprovar` or any write to `aprovados.lock`; `pos` compares a file snapshot (`build/arte/estado.json`) after Bash/Write/Edit/Blockbench calls and validates only what changed; `parar` blocks the end of a turn if this session left a blocking rule pending. Internal hook errors go to `build/arte/hook.log` and never block the session. Hook changes in `settings.json` need a session restart (or the `/hooks` review) to load.

Environment: **NixOS** (nixpkgs 25.05: X11 libs are `xorg.libX11` etc.).
- **JDK 21 exists only inside `nix-shell`.** Run every Gradle command through it. `org.gradle.java.installations.auto-download=false` stops foojay from fetching a generic dynamic JDK. Add new system dependencies to [shell.nix](shell.nix), never as downloaded binaries. It also exports the LWJGL native libs on `LD_LIBRARY_PATH` for `runClient`.
- **The project drive `/mnt/hd1t` is NTFS (`fuseblk`)**, owned by root with every file at mode 777:
  - git needs `core.fileMode=false` (already set in the repo config). New executable scripts must be marked with `git update-index --chmod=+x <file>`, as was done for `gradlew`;
  - the `safe.directory` exception for this folder lives in the user's home-manager config (`~/nixos-config/home/git.nix`). The global git config is read-only;
  - avoid symlinks and `:` in filenames.
- The Gradle cache stays in `~/.gradle` (ext4 root, ~50 GB free); don't move it to the NTFS drive.
- **Animation tooling:** Blockbench 5.1.6 (from nixos-unstable, declared in `~/nixos-config/home/dev.nix`) with the plugins MCP (`jasonjgardner/blockbench-mcp-plugin` v1.10.1, loaded from `~/.local/share/blockbench-plugins/mcp.js`, `risky_eval` off) and PAL Bend Player Tools. The `blockbench` MCP server in [.mcp.json](.mcp.json) is HTTP on `localhost:3000/bb-mcp` and only exists while Blockbench is open. Workflow, rig and references: [docs/animacoes/README.md](docs/animacoes/README.md). Export with PAL Bend's "Animations JSON" (not "PAL Emote", which loses data).

## Commands

Run everything inside the nix dev shell (`nix-shell`, or wrap one command as `nix-shell --run '...'`):

```bash
nix-shell --run './gradlew compileJava --console=plain --quiet 2>&1 | tail -n 35'   # standard compile check
nix-shell --run './gradlew build --console=plain 2>&1 | tail -n 35'                 # full build (jar in build/libs/)
nix-shell --run './gradlew runClient'                                                # test client in the isolated ./run/ dir
nix-shell --run './gradlew runGameTestServer --console=plain 2>&1 | tail -n 35'     # headless GameTests (namespace stealthcover)
nix-shell --run './gradlew test --console=plain 2>&1 | tail -n 35'                  # JUnit tests in src/test: game classes, no running game (also run by `check`/`build`)
nix-shell --run './gradlew verificarArte verificarPoses --console=plain 2>&1 | tail -n 35'  # art kit rules + pose checker (also run by `check`/`build`)
```

`verificarArte` (`tools/arte-kit/arte.py verificar --tudo`) and `verificarPoses` (`docs/animacoes/verificar_poses.py`) are Exec tasks on `python3` (from `shell.nix`) wired only into `check`; `compileJava` and `runClient` don't depend on them. Each has declared inputs and a marker in `build/verificar/`, so an unchanged tree is `UP-TO-DATE` (the pose check takes ~50 s the first time); a failure leaves no marker.

`runClient` streams a lot of log output. Run it in the background and read `run/logs/latest.log` with `awk`/`tail` instead of loading the stream into context. Other MDG run configs: `runServer` (`--nogui`) and `runData` (datagen into `src/generated/resources`).

The published jar leaves out the GameTests and the test lab (`gametest/`, `lab/` and `data/stealthcover/structure/`, excluded in the `jar` task); `runGameTestServer` runs them from the class folder.

In game: `F3+B` shows hitboxes, `F3+T` reloads assets (animations), and `/debug` or the Spark profiler shows MSPT.

## Animations and packages (from "What is being built")

- **Animations** are made in Blockbench (via the Blockbench MCP) and played with Player Animation Library (PAL) `ModifierLayer`s. The torso bone is named `torso` (`body` moves the whole player). The JSONs go in `src/main/resources/assets/<modid>/player_animations/`.

Planned packages under `io.github.caioneves214.stealthcover`: `cover` (state, player data, `CoverScanner`, `CoverMovementHandler`), `stealth` (`VisionSensor`, `MultiPointRaycaster`, `SuspicionTracker`), `network` (C2S intents, S2C state/suspicion sync), `mixin` (only where no NeoForge event exists, e.g. the camera offset; the hitbox needs none), `command` (debug), `client` (animation layers, keybinds, suspicion HUD).
