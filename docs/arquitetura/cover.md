# Cover system (Etapas 0-2): state, server authority, scanner, movement, keys

Detail moved out of CLAUDE.md. Loaded on demand by the `stealthcover-cover` skill.

**Etapa 0 (bootstrap) done:** a NeoForge 1.21.1 project built from the official **ModDevGradle** MDK (the blueprint named NeoGradle; MDG is NeoForge's current recommendation), [shell.nix](shell.nix), and a git repo. **Etapa 1 (contracts) done** on `feat/core-cover-stealth`:
- **State:** `cover/CoverState` holds the transition table and the hitbox for each state. `cover/PlayerCoverData` lives in a transient Data Attachment (`ModAttachments.COVER`, never saved).
- **Single writer:** `cover/CoverManager` is the only server-side writer. It validates the transition, stores it, calls `refreshDimensions()`, and syncs to self and trackers.
- **Payloads** (`network/`): C2S `CoverActionPayload` (intent only: TOGGLE_COVER, PEEK_START/END, LEAVE_COVER); S2C `CoverStateSyncPayload` (entity id, so remote players resize too) and `SuspicionSyncPayload`.
- **Hitbox:** applied through NeoForge's `EntityEvent.Size` in `cover/CoverEvents`, **not a Mixin**. Eye height is part of `EntityDimensions`, and the event fires on both sides on every `refreshDimensions()`, sneaking included.
- **Client:** `client/ClientPayloadHandler` is only reached through lambdas in `ModNetwork`, so a dedicated server never loads it.
- **Debug:** `/stealthcover state <state>` and `/stealthcover info` (op 2).

**Etapa 2 (cover mechanics) done:**
- **Geometry:** `cover/CoverScanner` reads real collision shapes (wall ≥0.9 high; low cover if under the 1.27 peek eye). It runs only on entry, dash and column change, and returns a `cover/CoverTrack` (line + edge-lock bounds) that is cached and synced. On entry (`findNearest`) the face in front of the view always wins over a closer one; faces beside it only count when none is in front, and one behind only when the player is already at it (≤1 block), so V never sends the player backwards to a wall they are not looking at.
- **Movement:** the client simulates it (`client/CoverClientMovement`, math in `cover/CoverMovementHandler`); the server decides every transition and corrects drift in `CoverManager#tick`.
- **Keys:** V cover (taking cover needs Shift held: the client doesn't send the intent without it and `CoverManager#enterCover` refuses without `isShiftKeyDown()`; V never leaves cover; holding Shift doesn't cancel the sprint on the server, so the slide entry still works), R peek (hold), B over-the-shoulder camera (see Etapa 4).
- **Cover to cover:** in `IN_COVER`, V (no Shift needed) runs `CoverManager#switchCover` → `CoverScanner.findDash` (aim direction, ≤7 blocks, from anywhere along the wall) and starts a `COVER_DASH` to that cover; with none reachable it only shows "No cover in that direction". `client/CoverIndicator` shows the same target (outline + V keycap) only while one is reachable. The old G dash key and `DASH` action were removed.
- **Leaving cover:** only by walking away from the wall (V never leaves) (S facing the wall, W with the back to it; the input must point within ~26 degrees of straight away, so diagonals such as S+A don't leave). `client/CoverClientMovement` detects it on the rising edge of the press (a key already held on entry doesn't count) and sends the C2S intent `LEAVE_COVER`, which the server honours only in `IN_COVER` and which never enters cover, unlike `TOGGLE_COVER`.
- **Tests:** `gametest/CoverScannerGameTests`, template `data/stealthcover/structure/empty.nbt`.

## State machine (from "What is being built")

- **Player state machine** `CoverState`: `NONE → SLIDING_TO_COVER → IN_COVER ⇄ PEEKING`, plus `COVER_DASH` (a crouched run to another cover ≤7 blocks away, also used to walk into the first one). Entry (V) depends on the server's sprint flag: sprinting → `SLIDING_TO_COVER`; otherwise `COVER_DASH`, or straight to `IN_COVER` when already at the wall. The hitbox height is ~1.0f in `IN_COVER`/`COVER_DASH`, ~1.5f in `PEEKING` and 1.8f in `NONE`.
