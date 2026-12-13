package io.github.caioneves214.stealthcover.stealth;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.network.SuspicionSyncPayload;
import java.util.Collection;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.TagKey;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.target.TargetGoal;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.network.PacketDistributor;

/**
 * Perception of the mobs in the {@link #PERCEPTIVE} tag (server only), for players in stealth
 * ({@link StealthMode}); the others are left to vanilla. Evaluated every {@link #INTERVAL} ticks,
 * cheapest filter first: distance, vision cone, raycasts.
 */
public final class VisionSensor {
    /** Mobs that notice players in stealth through this system instead of vanilla line of sight. */
    public static final TagKey<EntityType<?>> PERCEPTIVE = TagKey.create(Registries.ENTITY_TYPE,
            ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "stealth_perception"));
    public static final int INTERVAL = 4;
    private static final double MAX_RANGE = 32;
    /** Half of a 100 degree field of view. */
    private static final double FOV_COS = Math.cos(50 * Mth.DEG_TO_RAD);
    private static final float SYNC_STEP = 0.05F;

    private VisionSensor() {}

    /** Body points of {@code player} that {@code mob} sees right now: 0, 1 or 2 (two or more). */
    public static int visiblePoints(Mob mob, Player player) {
        double range = Math.min(mob.getAttributeValue(Attributes.FOLLOW_RANGE), MAX_RANGE)
                * player.getVisibilityPercent(mob);
        if (mob.distanceToSqr(player) > range * range) {
            return 0;
        }
        Vec3 toPlayer = player.getEyePosition().subtract(mob.getEyePosition()).normalize();
        if (mob.getViewVector(1.0F).dot(toPlayer) < FOV_COS) {
            return 0;
        }
        return MultiPointRaycaster.visiblePoints(mob, player);
    }

    /** One perception step of {@code mob} over the players of its level. */
    public static void evaluate(Mob mob, Collection<? extends Player> players) {
        SuspicionTracker tracker = mob.hasData(ModAttachments.SUSPICION)
                ? mob.getData(ModAttachments.SUSPICION)
                : null;
        Set<UUID> present = new HashSet<>();
        for (Player player : players) {
            if (!mob.canAttack(player) || player.isSpectator()) {
                continue; // forgotten below
            }
            UUID id = player.getUUID();
            SuspicionTracker.Entry entry = tracker == null ? null : tracker.get(id);
            if (!StealthMode.active(player)) {
                if (entry != null) {
                    release(mob, player, entry);
                    tracker.entries().remove(id);
                }
                continue;
            }
            // A chase that began in vanilla: entering stealth doesn't end it, hiding does.
            boolean chasing = mob.getTarget() == player && (entry == null || !entry.engaged);
            int points = visiblePoints(mob, player);
            if (entry == null) {
                if (points == 0 && !chasing) {
                    continue;
                }
                tracker = mob.getData(ModAttachments.SUSPICION);
                entry = tracker.getOrCreate(id);
            }
            present.add(id);
            if (chasing) {
                entry.add(1);
                entry.visiblePoints = points;
                // Before the update: unseen, it already drains, and the client would never get the 1.0.
                sync(mob, player, entry);
            }
            update(mob, player, entry, points);
        }
        if (tracker == null) {
            return;
        }
        // Gone players (dead, left, creative) and fully forgotten ones.
        var iterator = tracker.entries().entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<UUID, SuspicionTracker.Entry> known = iterator.next();
            if (!present.contains(known.getKey()) || known.getValue().level <= 0) {
                forget(mob, known.getKey(), known.getValue());
                iterator.remove();
            }
        }
    }

    private static void update(Mob mob, Player player, SuspicionTracker.Entry entry, int points) {
        Vec3 pos = player.position();
        double speed = entry.lastPos == null ? 0
                : Math.hypot(pos.x - entry.lastPos.x, pos.z - entry.lastPos.z) / INTERVAL;
        entry.lastPos = pos;
        entry.visiblePoints = points;
        int light = mob.level().getMaxLocalRawBrightness(BlockPos.containing(player.getEyePosition()));
        entry.add(SuspicionTracker.ratePerTick(points, light, speed, mob.distanceTo(player)) * INTERVAL);
        sync(mob, player, entry);

        LivingEntity target = mob.getTarget();
        if (entry.level >= 1 && (target == null || !target.isAlive())) {
            mob.setTarget(player);
        }
    }

    /** The player left stealth: hand the mob back to vanilla, which decides by itself whether to keep the target. */
    private static void release(Mob mob, Player player, SuspicionTracker.Entry entry) {
        // The sensor sets targets without a goal; with none running, nothing in vanilla would ever drop this one.
        if (entry.engaged && mob.getTarget() == player && !hasRunningTargetGoal(mob)) {
            mob.setTarget(null);
        }
        clearClient(mob, player.getUUID(), entry);
    }

    private static boolean hasRunningTargetGoal(Mob mob) {
        return mob.targetSelector.getAvailableGoals().stream()
                .anyMatch(goal -> goal.isRunning() && goal.getGoal() instanceof TargetGoal);
    }

    /** Being attacked gives an attacker in stealth away at once; outside it vanilla retaliation is enough. */
    public static void alert(Mob mob, Player attacker) {
        if (!StealthMode.active(attacker) || !mob.canAttack(attacker)) {
            return;
        }
        SuspicionTracker.Entry entry = mob.getData(ModAttachments.SUSPICION).getOrCreate(attacker.getUUID());
        entry.add(1);
        sync(mob, attacker, entry);
    }

    /** The gate on {@code setTarget}: a player in stealth only once the mob has fully detected them. */
    public static boolean mayTarget(Mob mob, Player player) {
        if (!StealthMode.active(player)) {
            return true;
        }
        if (!mob.hasData(ModAttachments.SUSPICION)) {
            return false;
        }
        SuspicionTracker.Entry entry = mob.getData(ModAttachments.SUSPICION).get(player.getUUID());
        return entry != null && entry.engaged;
    }

    /** The mob is leaving the world: clear its indicator on every client that has one. */
    static void forgetAll(Mob mob) {
        SuspicionTracker tracker = mob.getData(ModAttachments.SUSPICION);
        tracker.entries().forEach((id, entry) -> clearClient(mob, id, entry));
        tracker.entries().clear();
    }

    private static void forget(Mob mob, UUID player, SuspicionTracker.Entry entry) {
        entry.engaged = false;
        if (mob.getTarget() instanceof Player target && target.getUUID().equals(player)) {
            mob.setTarget(null);
        }
        clearClient(mob, player, entry);
    }

    private static void clearClient(Mob mob, UUID player, SuspicionTracker.Entry entry) {
        if (entry.sent > 0 && mob.getServer() != null) {
            ServerPlayer receiver = mob.getServer().getPlayerList().getPlayer(player);
            if (receiver != null) {
                PacketDistributor.sendToPlayer(receiver, new SuspicionSyncPayload(mob.getId(), 0, false));
            }
            entry.sent = 0;
            entry.sentSeen = false;
        }
    }

    /** Only meaningful changes reach the observed player. */
    private static void sync(Mob mob, Player player, SuspicionTracker.Entry entry) {
        float level = entry.level;
        boolean reachedEnd = (level <= 0 || level >= 1) && level != entry.sent;
        // Whether the mob sees the player decides if its arrow follows it or stays where it last saw them.
        boolean seen = entry.visiblePoints > 0;
        boolean seenChanged = level > 0 && seen != entry.sentSeen;
        if (player instanceof ServerPlayer receiver
                && (reachedEnd || seenChanged || Math.abs(level - entry.sent) >= SYNC_STEP)) {
            PacketDistributor.sendToPlayer(receiver, new SuspicionSyncPayload(mob.getId(), level, seen));
            entry.sent = level;
            entry.sentSeen = seen;
        }
    }
}
