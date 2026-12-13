package io.github.caioneves214.stealthcover.stealth;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.EntityLeaveLevelEvent;
import net.neoforged.neoforge.event.entity.living.LivingChangeTargetEvent;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.tick.EntityTickEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/** Server hooks of mob perception. NeoForge events only, no Mixins. */
@EventBusSubscriber(modid = StealthCover.MODID)
public final class StealthEvents {
    private StealthEvents() {}

    @SubscribeEvent
    static void onEntityTick(EntityTickEvent.Post event) {
        if (event.getEntity() instanceof Mob mob && mob.level() instanceof ServerLevel level
                // Spread the mobs over different ticks.
                && (mob.tickCount + mob.getId()) % VisionSensor.INTERVAL == 0
                && mob.getType().is(VisionSensor.PERCEPTIVE) && mob.isAlive() && !mob.isNoAi()) {
            VisionSensor.evaluate(mob, level.players());
        }
    }

    @SubscribeEvent
    static void onPlayerTick(PlayerTickEvent.Post event) {
        if (event.getEntity() instanceof ServerPlayer player) {
            StealthMode.track(player);
        }
    }

    /** Vanilla goals still propose targets; a player in stealth is accepted only once detected. */
    @SubscribeEvent
    static void onChangeTarget(LivingChangeTargetEvent event) {
        if (event.getEntity() instanceof Mob mob && event.getNewAboutToBeSetTarget() instanceof Player player
                && mob.getType().is(VisionSensor.PERCEPTIVE) && !VisionSensor.mayTarget(mob, player)) {
            event.setCanceled(true);
        }
    }

    @SubscribeEvent
    static void onDamage(LivingDamageEvent.Post event) {
        if (event.getEntity() instanceof Mob mob && event.getSource().getEntity() instanceof Player player
                && !mob.level().isClientSide && mob.getType().is(VisionSensor.PERCEPTIVE)) {
            VisionSensor.alert(mob, player);
        }
    }

    @SubscribeEvent
    static void onLeaveLevel(EntityLeaveLevelEvent event) {
        if (event.getEntity() instanceof Mob mob && !event.getLevel().isClientSide()
                && mob.hasData(ModAttachments.SUSPICION)) {
            VisionSensor.forgetAll(mob);
        }
    }
}
