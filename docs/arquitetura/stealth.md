# Mob stealth perception (Etapa 3)

Detail moved out of CLAUDE.md. Loaded on demand by the `stealthcover-stealth` skill.

**Etapa 3 (mob stealth perception) done:**
- **Who:** vanilla hostiles listed in the entity type tag `stealthcover:stealth_perception` (no custom `StealthMob` entity; brain-based mobs and endermen are left out).
- **When:** only while the player is in stealth. `stealth/StealthMode` is the single definition: Shift held or any cover state (`isSneaking`, both sides), plus 10 ticks of grace on the server (`active`, stored in the transient `ModAttachments.STEALTH_UNTIL`). The grace covers leaving cover with Shift held: cover consumes the key on the client, so the server sees a few ticks of neither. **Outside stealth, mobs are exactly vanilla.**
- **Entering stealth** while a mob already chases the player keeps the chase: the sensor adopts it as engaged (level 1.0) and it ends only when the level drains, by hiding.
- **Leaving stealth** removes the suspicion entry (`VisionSensor.release`) and hands the mob back to vanilla. The target is dropped only if no `TargetGoal` is running, because then nothing in vanilla would ever clear a target the sensor set.
- **Sensor:** `stealth/VisionSensor` runs every 4 ticks (range → 100° cone → `stealth/MultiPointRaycaster`). `stealth/SuspicionTracker` holds the per-player level and rates, in a transient attachment (`ModAttachments.SUSPICION`).
- **Distance:** a mob fills its level more slowly the farther the player is: full speed up to 4 blocks (`SuspicionTracker.FULL_SPEED_DISTANCE`), then the fill is multiplied by `4 / distance` (8 blocks take twice as long, 24 six times). Only the fill: forgetting (-0.02/tick) does not depend on distance. `SuspicionTracker.ratePerTick(points, light, speed, distance)`.
- **"Sees you" flag:** `SuspicionSyncPayload(mobId, level, seen)`; `seen` is true when the last evaluation had visible points. It is sent when the level changes by 0.05 or when `seen` flips (`Entry.sentSeen`). The HUD uses it so enemies that cannot see the player are never shown through walls (see animacoes-camera.md, Suspicion HUD).
- **Targeting:** `stealth/StealthEvents` cancels `LivingChangeTargetEvent` for a player in stealth until the level reaches 1.0; the mob stays engaged until it drains to 0. Being hit fills it at once. No Mixin.
- **Corner peek:** the hitbox doesn't lean; only the head raycast point moves past the corner (`CoverTrack#leanAlong`). Camera and animation must match it in Etapa 4.
- **Debug:** `/stealthcover suspicion` toggles a live action bar readout (`vanilla (not in stealth)` while the system is off).
- **Tests:** `gametest/VisionGameTests`.

## Detection levels (from "What is being built")

- **Mob perception**, in stealth only, replaces vanilla line of sight with `detectionLevel` (0→1). It is filled by: 0 visible points → decay of −0.02f/tick; 1 point → slow, scaled by light (0.3 dark to 1.0 full); 2–3 points → fast. `setTarget` is called only at 1.0.
