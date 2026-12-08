package io.github.caioneves214.stealthcover.cover;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EntityDimensions;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.EntityEvent;
import net.neoforged.neoforge.event.entity.living.LivingKnockBackEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/** Game-bus hooks of the cover system (both sides unless noted). */
@EventBusSubscriber(modid = StealthCover.MODID)
public final class CoverEvents {
    private CoverEvents() {}

    /**
     * Hitbox: NeoForge's size event replaces the Mixins on Player#getDimensions and
     * getStandingEyeHeight (eye height is part of EntityDimensions since 1.20.5), so there's
     * no conflict risk with Sodium/Lithium. It fires on every refreshDimensions(), both sides.
     */
    @SubscribeEvent
    static void onEntitySize(EntityEvent.Size event) {
        if (event.getEntity() instanceof Player player) {
            EntityDimensions cover = ModAttachments.stateOf(player).dimensions();
            if (cover != null) {
                event.setNewSize(cover);
            }
        }
    }

    /** A client starts seeing a player: tell it that player's cover state (server). */
    @SubscribeEvent
    static void onStartTracking(PlayerEvent.StartTracking event) {
        if (event.getTarget() instanceof ServerPlayer target && event.getEntity() instanceof ServerPlayer receiver
                && ModAttachments.stateOf(target).isInCover()) {
            CoverManager.syncTo(target, receiver);
        }
    }

    /** The client gets a new player entity on dimension change: start over outside cover (server). */
    @SubscribeEvent
    static void onChangedDimension(PlayerEvent.PlayerChangedDimensionEvent event) {
        if (event.getEntity() instanceof ServerPlayer player && ModAttachments.stateOf(player).isInCover()) {
            CoverManager.exitCover(player);
        }
    }

    /** Being hit pushes the player out of cover (server). */
    @SubscribeEvent
    static void onKnockBack(LivingKnockBackEvent event) {
        if (event.getEntity() instanceof ServerPlayer player && ModAttachments.stateOf(player).isInCover()) {
            CoverManager.exitCover(player);
        }
    }

    @SubscribeEvent
    static void onPlayerTick(PlayerTickEvent.Post event) {
        if (event.getEntity() instanceof ServerPlayer player && ModAttachments.stateOf(player).isInCover()) {
            CoverManager.tick(player);
        }
    }
}
