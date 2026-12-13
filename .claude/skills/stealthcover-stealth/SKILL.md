---
name: stealthcover-stealth
description: Use when changing or debugging mob perception in the stealthcover mod - StealthMode, VisionSensor, MultiPointRaycaster, SuspicionTracker, StealthEvents targeting, the stealth_perception entity tag, or the VisionGameTests.
---

# Mob stealth perception

Full detail: [docs/arquitetura/stealth.md](../../../docs/arquitetura/stealth.md).

- Vanilla hostiles in the entity type tag `stealthcover:stealth_perception` only (no custom mob; brain-based mobs and endermen are out).
- Active only in stealth: `stealth/StealthMode` (Shift or any cover state, plus 10 ticks of grace on the server) is the single definition. Outside it mobs are exactly vanilla: keep every hook behind `StealthMode.active`.
- Entering stealth adopts a running vanilla chase as engaged; leaving it (`VisionSensor.release`) removes the entry and drops the target only if no `TargetGoal` is running.
- `stealth/VisionSensor` runs every 4 ticks with early exits in this order: range → 100° cone (dot with `getViewVector`) → `MultiPointRaycaster` (head → torso → feet). Never run the raycast every tick.
- `detectionLevel` 0→1 in `stealth/SuspicionTracker` (transient `ModAttachments.SUSPICION`): 0 visible points decay −0.02f/tick; 1 point slow, scaled by light (0.3 dark to 1.0 full); 2–3 points fast. `setTarget` only at 1.0.
- `stealth/StealthEvents` cancels `LivingChangeTargetEvent` (player in stealth) until 1.0; the mob stays engaged until it drains to 0; being hit fills it at once. No Mixin.
- The corner peek moves only the head raycast point (`CoverTrack#leanAlong`); the hitbox doesn't lean.
- Debug: `/stealthcover suspicion` (live action bar). Tests: `gametest/VisionGameTests`.
