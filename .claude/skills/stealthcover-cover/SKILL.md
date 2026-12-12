---
name: stealthcover-cover
description: Use when changing or debugging the cover system of the stealthcover mod - CoverState/CoverManager, CoverScanner and CoverTrack, cover movement, the V/R/G keys and the Shift rule, C2S/S2C payloads, hitbox sizing, or the scanner GameTests.
---

# Cover system

Full detail: [docs/arquitetura/cover.md](../../../docs/arquitetura/cover.md). Read it before editing; this is only the invariants.

- **State** `NONE → SLIDING_TO_COVER → IN_COVER ⇄ PEEKING`, plus `COVER_DASH`. Table and hitbox per state in `cover/CoverState`; data in the transient attachment `ModAttachments.COVER` (`cover/PlayerCoverData`).
- **Server authority:** `cover/CoverManager` is the only writer (validates, stores, `refreshDimensions()`, syncs to self and trackers). The client only sends intents (`network/CoverActionPayload`: TOGGLE_COVER, PEEK_START/END, DASH, LEAVE_COVER) and simulates movement (`client/CoverClientMovement`, math in `cover/CoverMovementHandler`); the server corrects drift in `CoverManager#tick`.
- **Hitbox** comes from `EntityEvent.Size` in `cover/CoverEvents`, never a Mixin.
- **Entry:** V needs Shift held (client doesn't send it, `enterCover` refuses without `isShiftKeyDown()`); leaving with V needs none. Sprinting → slide. `CoverScanner.findNearest` picks the face in front of the view first, beside it second, behind only within 1 block.
- **Scanner budget:** `CoverScanner` reads real `getCollisionShape`s and runs only on entry, dash and column change; result is a cached, synced `CoverTrack`. Never scan every tick.
- **Before changing** `CoverState`, the payloads or `CoverManager`: run `trace_path` (inbound) on the symbol with `codebase-memory-mcp` to list every client and server dependent.
- **Tests:** `gametest/CoverScannerGameTests` (template `data/stealthcover/structure/empty.nbt`); run `nix-shell --run './gradlew runGameTestServer --console=plain 2>&1 | tail -n 35'`.
- Debug commands: `/stealthcover state <state>`, `/stealthcover info`.
