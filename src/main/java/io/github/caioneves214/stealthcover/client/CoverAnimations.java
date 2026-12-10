package io.github.caioneves214.stealthcover.client;

import com.zigythebird.playeranim.animation.PlayerAnimResources;
import com.zigythebird.playeranim.animation.PlayerAnimationController;
import com.zigythebird.playeranim.api.PlayerAnimationAccess;
import com.zigythebird.playeranim.api.PlayerAnimationFactory;
import com.zigythebird.playeranimcore.animation.layered.ModifierLayer;
import com.zigythebird.playeranimcore.animation.layered.modifier.AbstractFadeModifier;
import com.zigythebird.playeranimcore.easing.EasingType;
import com.zigythebird.playeranimcore.enums.PlayState;
import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.fml.event.lifecycle.FMLClientSetupEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;

/**
 * Plays the cover animations (Player Animation Library) on every player in view. The client only
 * reads the cover state the server synced: it never decides anything, and never touches the hitbox.
 */
final class CoverAnimations {
    private static final ResourceLocation LAYER = id("cover");
    private static final int PRIORITY = 42;
    private static final int FADE_IN_TICKS = 4;
    private static final int FADE_OUT_TICKS = 6;
    /** A slide or the run into cover can last only a few ticks, so the pose has to arrive faster. */
    private static final int ENTRY_FADE_IN_TICKS = 2;
    /** Rising to peek and lowering again is a careful move, slower than the other switches. */
    private static final int PEEK_FADE_TICKS = 6;
    private static final String PEEK = "cover_peek";
    /** Horizontal blocks per tick above which a player in cover counts as moving. */
    private static final double MOVE_SPEED = 0.02;
    /** A step is straight (no sideways lean) while the sideways speed is below this share of the forward one. */
    private static final double STRAIGHT_RATIO = 0.35;

    /** Ticks a standing/walking pose must hold before it replaces the current one (arrival drift, jitter). */
    private static final int SETTLE_TICKS = 3;
    private static final Set<String> SETTLING = Set.of("cover_idle", "cover_walk", "cover_walk_back",
            "cover_strafe_left", "cover_strafe_right", "cover_strafe_back_left", "cover_strafe_back_right");

    private record Pending(String name, int ticks) {}

    /** Animation each player is currently showing ("" = none). */
    private static final Map<UUID, String> CURRENT = new HashMap<>();
    private static final Map<UUID, Pending> PENDING = new HashMap<>();
    private static final Set<String> MISSING = new HashSet<>();

    private CoverAnimations() {}

    static void register(FMLClientSetupEvent event) {
        PlayerAnimationFactory.ANIMATION_DATA_FACTORY.registerFactory(LAYER, PRIORITY,
                player -> new ModifierLayer<PlayerAnimationController>());
    }

    static void clear() {
        CURRENT.clear();
        PENDING.clear();
        MISSING.clear();
    }

    static void onClientTick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.level == null) {
            CURRENT.clear();
            PENDING.clear();
            return;
        }
        CURRENT.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        PENDING.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        for (AbstractClientPlayer player : mc.level.players()) {
            UUID uuid = player.getUUID();
            String wanted = wanted(player);
            if (wanted.equals(CURRENT.getOrDefault(uuid, ""))) {
                PENDING.remove(uuid);
                continue;
            }
            // Entering cover and ending a peek have no arrival drift to wait out.
            String current = CURRENT.getOrDefault(uuid, "");
            if (SETTLING.contains(wanted) && !current.isEmpty() && !current.equals(PEEK)) {
                Pending pending = PENDING.get(uuid);
                int ticks = pending != null && pending.name().equals(wanted) ? pending.ticks() + 1 : 1;
                if (ticks < SETTLE_TICKS) {
                    PENDING.put(uuid, new Pending(wanted, ticks));
                    continue;
                }
            }
            PENDING.remove(uuid);
            play(player, wanted);
        }
    }

    private static String wanted(AbstractClientPlayer player) {
        return switch (ModAttachments.stateOf(player)) {
            case NONE -> "";
            case SLIDING_TO_COVER -> "cover_enter_slide";
            case COVER_DASH -> "cover_dash";
            case PEEKING -> PEEK;
            case IN_COVER -> gait(player);
        };
    }

    /**
     * Idle or one of the six steps, from the movement relative to the body: vanilla turns the body toward the
     * view only within limits, so walking along a wall is usually forward or backward with some side to it.
     */
    private static String gait(AbstractClientPlayer player) {
        double yaw = Math.toRadians(player.yBodyRot);
        double dx = player.getX() - player.xo;
        double dz = player.getZ() - player.zo;
        double forward = -dx * Math.sin(yaw) + dz * Math.cos(yaw);
        double right = -dx * Math.cos(yaw) - dz * Math.sin(yaw);
        if (forward * forward + right * right < MOVE_SPEED * MOVE_SPEED) {
            return "cover_idle";
        }
        if (Math.abs(right) < Math.abs(forward) * STRAIGHT_RATIO) {
            return forward < 0 ? "cover_walk_back" : "cover_walk";
        }
        // A pure sidestep has forward speed around zero: only a clear retreat counts as backward.
        String step = forward < -0.01 ? "cover_strafe_back" : "cover_strafe";
        return step + (right > 0 ? "_right" : "_left");
    }

    @SuppressWarnings("unchecked")
    private static void play(AbstractClientPlayer player, String name) {
        var layer = (ModifierLayer<PlayerAnimationController>) PlayerAnimationAccess.getPlayerAnimationLayer(player, LAYER);
        if (layer == null) {
            return;
        }
        if (name.isEmpty()) {
            layer.replaceAnimationWithFade(
                    AbstractFadeModifier.standardFadeIn(FADE_OUT_TICKS, EasingType.EASE_IN_OUT_SINE), null);
        } else {
            if (!PlayerAnimResources.hasAnimation(id(name))) {
                if (MISSING.add(name)) {
                    StealthCover.LOGGER.warn("Missing player animation {}", id(name));
                }
                return;
            }
            // One controller per switch, so the outgoing animation keeps playing while the fade blends it out.
            var controller = new PlayerAnimationController(player, (self, data, setter) -> PlayState.STOP);
            controller.triggerAnimation(id(name));
            layer.replaceAnimationWithFade(fade(CURRENT.getOrDefault(player.getUUID(), ""), name), controller);
        }
        StealthCover.LOGGER.debug("Cover animation for {}: {}", player.getScoreboardName(), name.isEmpty() ? "(none)" : name);
        CURRENT.put(player.getUUID(), name);
    }

    private static AbstractFadeModifier fade(String from, String to) {
        if (from.equals(PEEK) || to.equals(PEEK)) {
            return AbstractFadeModifier.standardFadeIn(PEEK_FADE_TICKS, EasingType.EASE_IN_OUT_SINE);
        }
        boolean entering = to.equals("cover_enter_slide") || (to.equals("cover_dash") && from.isEmpty());
        return AbstractFadeModifier.standardFadeIn(entering ? ENTRY_FADE_IN_TICKS : FADE_IN_TICKS,
                EasingType.EASE_OUT_CUBIC);
    }

    private static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, path);
    }
}
