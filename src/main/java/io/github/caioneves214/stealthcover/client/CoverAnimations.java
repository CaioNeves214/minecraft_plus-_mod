package io.github.caioneves214.stealthcover.client;

import dev.kosmx.playerAnim.api.layered.IAnimation;
import dev.kosmx.playerAnim.api.layered.ModifierLayer;
import dev.kosmx.playerAnim.api.layered.modifier.AbstractFadeModifier;
import dev.kosmx.playerAnim.core.util.Ease;
import dev.kosmx.playerAnim.minecraftApi.PlayerAnimationAccess;
import dev.kosmx.playerAnim.minecraftApi.PlayerAnimationFactory;
import dev.kosmx.playerAnim.minecraftApi.PlayerAnimationRegistry;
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
 * Plays the cover animations (PlayerAnimationLib) on every player in view. The client only
 * reads the cover state the server synced: it never decides anything, and never touches the hitbox.
 */
final class CoverAnimations {
    private static final ResourceLocation LAYER = id("cover");
    private static final int PRIORITY = 42;
    private static final int FADE_IN_TICKS = 4;
    private static final int FADE_OUT_TICKS = 6;
    /** Blocks per tick along the body's left-right axis above which a player counts as strafing. */
    private static final double STRAFE_SPEED = 0.02;

    /** Ticks a standing/strafing pose must hold before it replaces the current one (arrival drift, jitter). */
    private static final int SETTLE_TICKS = 3;
    private static final Set<String> SETTLING = Set.of("cover_idle", "cover_strafe_left", "cover_strafe_right");

    private record Pending(String name, int ticks) {}

    /** Animation each player is currently showing ("" = none). */
    private static final Map<UUID, String> CURRENT = new HashMap<>();
    private static final Map<UUID, Pending> PENDING = new HashMap<>();
    private static final Set<String> MISSING = new HashSet<>();

    private CoverAnimations() {}

    static void register(FMLClientSetupEvent event) {
        PlayerAnimationFactory.ANIMATION_DATA_FACTORY.registerFactory(LAYER, PRIORITY,
                player -> new ModifierLayer<IAnimation>());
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
            if (SETTLING.contains(wanted)) {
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
            case PEEKING -> "cover_peek";
            case IN_COVER -> {
                double side = lateralSpeed(player);
                yield side > STRAFE_SPEED ? "cover_strafe_right"
                        : side < -STRAFE_SPEED ? "cover_strafe_left"
                        : "cover_idle";
            }
        };
    }

    /** Speed along the body's right-hand side, in blocks per tick (negative = to the left). */
    private static double lateralSpeed(AbstractClientPlayer player) {
        double yaw = Math.toRadians(player.yBodyRot);
        double dx = player.getX() - player.xo;
        double dz = player.getZ() - player.zo;
        return -dx * Math.cos(yaw) - dz * Math.sin(yaw);
    }

    @SuppressWarnings("unchecked")
    private static void play(AbstractClientPlayer player, String name) {
        var layer = (ModifierLayer<IAnimation>) PlayerAnimationAccess.getPlayerAssociatedData(player).get(LAYER);
        if (layer == null) {
            return;
        }
        if (name.isEmpty()) {
            layer.replaceAnimationWithFade(AbstractFadeModifier.standardFadeIn(FADE_OUT_TICKS, Ease.INOUTSINE), null);
        } else {
            var animation = PlayerAnimationRegistry.getAnimation(id(name));
            if (animation == null) {
                if (MISSING.add(name)) {
                    StealthCover.LOGGER.warn("Missing player animation {}", id(name));
                }
                return;
            }
            layer.replaceAnimationWithFade(AbstractFadeModifier.standardFadeIn(FADE_IN_TICKS, Ease.OUTCUBIC),
                    animation.playAnimation());
        }
        StealthCover.LOGGER.debug("Cover animation for {}: {}", player.getScoreboardName(), name.isEmpty() ? "(none)" : name);
        CURRENT.put(player.getUUID(), name);
    }

    private static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, path);
    }
}
