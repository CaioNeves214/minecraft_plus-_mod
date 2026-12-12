package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.StealthCover;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.common.NeoForge;

/**
 * Client-only entry point (never loaded on a dedicated server).
 * Keybinds, PlayerAnimationLib layers and the camera offset are registered from here.
 * The client never changes the hitbox: it only sends intents and renders.
 */
@Mod(value = StealthCover.MODID, dist = Dist.CLIENT)
public final class StealthCoverClient {
    public StealthCoverClient(IEventBus modEventBus, ModContainer modContainer) {
        modEventBus.addListener(CoverKeyMappings::register);
        modEventBus.addListener(CoverAnimations::register);
        modEventBus.addListener(AimReticle::register);
        modEventBus.addListener(CoverIndicator::register);
        NeoForge.EVENT_BUS.addListener(CoverKeyMappings::onClientTick);
        NeoForge.EVENT_BUS.addListener(CoverClientMovement::onMovementInput);
        NeoForge.EVENT_BUS.addListener(CoverAnimations::onClientTick);
        NeoForge.EVENT_BUS.addListener(ShoulderCamera::onClientTick);
        NeoForge.EVENT_BUS.addListener(ShoulderCamera::onDistance);
        NeoForge.EVENT_BUS.addListener(AimReticle::onFov);
        NeoForge.EVENT_BUS.addListener(CoverIndicator::onClientTick);
        NeoForge.EVENT_BUS.addListener(CoverIndicator::onRenderLevel);
        NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut event) -> {
            ClientPayloadHandler.clear();
            CoverAnimations.clear();
            ShoulderCamera.reset();
            CoverIndicator.reset();
        });
        StealthCover.LOGGER.info("Stealth & Cover client loading");
    }
}
