# Mob stealth perception (Etapa 3)

Detail moved out of CLAUDE.md. Loaded on demand by the `stealthcover-stealth` skill.

**Etapa 3 (mob stealth perception) done:**
- **Who:** vanilla hostiles listed in the entity type tag `stealthcover:stealth_perception` (no custom `StealthMob` entity; brain-based mobs and endermen are left out).
- **Sensor:** `stealth/VisionSensor` runs every 4 ticks (range → 100° cone → `stealth/MultiPointRaycaster`). `stealth/SuspicionTracker` holds the per-player level and rates, in a transient attachment (`ModAttachments.SUSPICION`).
- **Targeting:** `stealth/StealthEvents` cancels `LivingChangeTargetEvent` until the level reaches 1.0; the mob stays engaged until it drains to 0. Being hit fills it at once. No Mixin.
- **Corner peek:** the hitbox doesn't lean; only the head raycast point moves past the corner (`CoverTrack#leanAlong`). Camera and animation must match it in Etapa 4.
- **Debug:** `/stealthcover suspicion` toggles a live action bar readout.
- **Tests:** `gametest/VisionGameTests`.

## Detection levels (from "What is being built")

- **Mob perception** replaces vanilla line of sight with `detectionLevel` (0→1). It is filled by: 0 visible points → decay of −0.02f/tick; 1 point → slow, scaled by light (0.3 dark to 1.0 full); 2–3 points → fast. `setTarget` is called only at 1.0.
