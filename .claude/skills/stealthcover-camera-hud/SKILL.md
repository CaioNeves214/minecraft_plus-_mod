---
name: stealthcover-camera-hud
description: Use when changing the over-the-shoulder camera, the CameraMixin, the aim reticle, or the Shift cover indicator (outline and V keycap label) in the stealthcover mod.
---

# Camera, reticle and cover indicator

Detail: [docs/arquitetura/animacoes-camera.md](../../../docs/arquitetura/animacoes-camera.md) (Camera, Auto camera, Reticle, Cover indicator bullets).

- **`client/ShoulderCamera`** (key B): third person back view, 3.0 blocks behind (2.6 in cover), shifted 0.75 (0.9) to one shoulder. Distance via `CalculateDetachedCameraDistanceEvent`; the sideways shift has no event, so `mixin/CameraMixin` (client-only, `stealthcover.mixins.json`) hooks the tail of `Camera#setup`. Auto-on when entering cover, auto-off on leaving; a manual B or F5 wins until the next entry.
- **`client/AimReticle`:** draws the crosshair sprite where the player's aim ray lands, projected through the camera. `AimReticle.project(...)` is the shared world-to-GUI projection.
- **`client/CoverIndicator`:** while Shift is held outside cover, scans with `CoverScanner.findNearest` every 3 ticks (same call as the server's V) and draws one white outline that follows the wall's blocks (merged collision shapes, never around air) plus a small V keycap with "Cover" hanging above it (`SCALE` 0.75). Client-only, purely visual.
- **Textures** used by the indicator follow the texture rules: use the `stealthcover-textures` skill.
- All of this is client-side; the client never changes the hitbox or the cover state.
- Verify visually in game (runClient + screenshots); these features are not covered by GameTests.
