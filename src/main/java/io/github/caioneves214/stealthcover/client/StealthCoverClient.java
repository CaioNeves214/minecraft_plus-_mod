package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.StealthCover;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;

/**
 * Client-only entry point (never loaded on a dedicated server).
 * Keybinds, PlayerAnimationLib layers, camera offset and the suspicion HUD are registered from here.
 * The client never changes the hitbox: it only sends intents and renders.
 */
@Mod(value = StealthCover.MODID, dist = Dist.CLIENT)
public final class StealthCoverClient {
    public StealthCoverClient(IEventBus modEventBus, ModContainer modContainer) {
        StealthCover.LOGGER.info("Stealth & Cover client loading");
    }
}
