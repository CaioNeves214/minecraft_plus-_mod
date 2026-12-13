package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.StealthCover;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.EventPriority;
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
        modEventBus.addListener(SuspicionHud::register);
        NeoForge.EVENT_BUS.addListener(CoverKeyMappings::onClientTick);
        NeoForge.EVENT_BUS.addListener(CoverAim::onUse);
        NeoForge.EVENT_BUS.addListener(CoverAim::onClientTick);
        NeoForge.EVENT_BUS.addListener(CoverClientMovement::onMovementInput);
        // Before the animations, which follow the side the lock settles on.
        NeoForge.EVENT_BUS.addListener(CoverBodyLock::onClientTick);
        NeoForge.EVENT_BUS.addListener(CoverBodyLock::onFrameStart);
        NeoForge.EVENT_BUS.addListener(CoverBodyLock::onRenderLevel);
        // Last, so a mod that cancels the render does it before the rotations are swapped.
        NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, CoverBodyLock::onRenderPlayer);
        NeoForge.EVENT_BUS.addListener(CoverBodyLock::onRenderPlayerDone);
        NeoForge.EVENT_BUS.addListener(CoverAnimations::onClientTick);
        NeoForge.EVENT_BUS.addListener(ShoulderCamera::onClientTick);
        NeoForge.EVENT_BUS.addListener(ShoulderCamera::onDistance);
        NeoForge.EVENT_BUS.addListener(AimReticle::onFov);
        NeoForge.EVENT_BUS.addListener(CoverIndicator::onClientTick);
        NeoForge.EVENT_BUS.addListener(CoverIndicator::onRenderLevel);
        NeoForge.EVENT_BUS.addListener(SuspicionHud::onClientTick);
        NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut event) -> {
            ClientPayloadHandler.clear();
            CoverAnimations.clear();
            CoverBodyLock.clear();
            CoverAim.reset();
            ShoulderCamera.reset();
            CoverIndicator.reset();
            SuspicionHud.reset();
        });
        StealthCover.LOGGER.info("Stealth & Cover client loading");
    }
}
