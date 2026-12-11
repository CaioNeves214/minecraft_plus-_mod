package io.github.caioneves214.stealthcover.client;

import com.zigythebird.playeranim.animation.PlayerAnimResources;
import com.zigythebird.playeranim.animation.PlayerAnimationController;
import com.zigythebird.playeranim.api.PlayerAnimationAccess;
import com.zigythebird.playeranim.api.PlayerAnimationFactory;
import com.zigythebird.playeranimcore.animation.layered.ModifierLayer;
import com.zigythebird.playeranimcore.animation.layered.modifier.AbstractFadeModifier;
import com.zigythebird.playeranimcore.animation.layered.modifier.AdjustmentModifier;
import com.zigythebird.playeranimcore.easing.EasingType;
import com.zigythebird.playeranimcore.enums.PlayState;
import com.zigythebird.playeranimcore.math.Vec3f;
import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ProjectileWeaponItem;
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
    /**
     * The peek with a bow or crossbow raised over the cover: {@code cover_aim_<gait>} (idle or one of the six steps,
     * walking at half speed), with {@code _lh} when the weapon arm is the left one.
     */
    private static final String AIM_PREFIX = "cover_aim_";
    private static final String LEFT_HANDED = "_lh";
    /** Ticks a bow takes to reach full draw. */
    private static final float DRAW_TICKS = 20;
    /**
     * How far the string arm travels in the raised aim pose: none, so the approved aim poses stay as they were. The
     * string arm eases back to them as the body rises into the peek.
     */
    private static final Vec3f DRAW_DELTA_AIM = new Vec3f(0, 0, 0);
    /** The same, from the crouched cover pose, where the weapon points down and only the string arm moves. */
    private static final Vec3f DRAW_DELTA_COVER = new Vec3f(-10, 50, 0);
    /** Ticks for the arms to take on (or give back) the head's pitch when the aim starts or ends. */
    private static final float AIM_PITCH_TICKS = 6;
    /** Ticks the drawn string arm takes to return after the arrow is loosed. */
    private static final float RELEASE_TICKS = 3;
    /** Horizontal blocks per tick above which a player in cover counts as moving. */
    private static final double MOVE_SPEED = 0.02;
    /** A step is straight (no sideways lean) while the sideways speed is below this share of the forward one. */
    private static final double STRAIGHT_RATIO = 0.35;

    /** Ticks a standing/walking pose must hold before it replaces the current one (arrival drift, jitter). */
    private static final int SETTLE_TICKS = 3;
    private static final Set<String> SETTLING = Set.of("cover_idle", "cover_walk", "cover_walk_back",
            "cover_strafe_left", "cover_strafe_right", "cover_strafe_back_left", "cover_strafe_back_right",
            "cover_aim_idle", "cover_aim_walk", "cover_aim_walk_back", "cover_aim_strafe_left",
            "cover_aim_strafe_right", "cover_aim_strafe_back_left", "cover_aim_strafe_back_right",
            "cover_aim_idle_lh", "cover_aim_walk_lh", "cover_aim_walk_back_lh", "cover_aim_strafe_left_lh",
            "cover_aim_strafe_right_lh", "cover_aim_strafe_back_left_lh", "cover_aim_strafe_back_right_lh");

    private record Pending(String name, int ticks) {}

    /** Animation each player is currently showing ("" = none). */
    private static final Map<UUID, String> CURRENT = new HashMap<>();
    private static final Map<UUID, Pending> PENDING = new HashMap<>();
    private static final Set<String> MISSING = new HashSet<>();
    /** 0..1 per player: how much of the head's pitch the raised arms follow (eased per tick). */
    private static final Map<UUID, Float> AIM_WEIGHT = new HashMap<>();
    /** 0..1 per player: how far the weapon is drawn (follows the use time, and falls fast on release). */
    private static final Map<UUID, Float> DRAW = new HashMap<>();
    /** Players whose weapon is in the left hand, kept while the string is drawn and released. */
    private static final Set<UUID> LEFT_WEAPON = new HashSet<>();

    private CoverAnimations() {}

    static void register(FMLClientSetupEvent event) {
        PlayerAnimationFactory.ANIMATION_DATA_FACTORY.registerFactory(LAYER, PRIORITY,
                player -> new ModifierLayer<PlayerAnimationController>(null, aimPitch(player)));
    }

    /**
     * Raised arms (the aim poses) follow where the head looks, like vanilla's bow pose: the animation holds
     * them level, and this adds the player's pitch to their X rotation, so the bow points where the arrow will go.
     * The string arm also travels back as the weapon is drawn.
     */
    private static AdjustmentModifier aimPitch(Player player) {
        return new AdjustmentModifier(bone -> {
            boolean right = bone.equals("right_arm");
            if (!right && !bone.equals("left_arm")) {
                return Optional.empty();
            }
            UUID uuid = player.getUUID();
            float weight = AIM_WEIGHT.getOrDefault(uuid, 0F);
            float draw = DRAW.getOrDefault(uuid, 0F);
            if (weight <= 0 && draw <= 0) {
                return Optional.empty();
            }
            float x = (float) Math.toRadians(player.getXRot()) * weight;
            float y = 0;
            float z = 0;
            boolean leftHanded = LEFT_WEAPON.contains(uuid);
            // The string arm is the one that doesn't hold the weapon: the left for a right-hand bow.
            if (draw > 0 && right == leftHanded) {
                float mirror = leftHanded ? -1 : 1;
                // Eased between the two poses while the body rises into the peek, so the arm keeps its hold.
                x += (float) Math.toRadians(Mth.lerp(weight, DRAW_DELTA_COVER.x(), DRAW_DELTA_AIM.x())) * draw;
                y += (float) Math.toRadians(Mth.lerp(weight, DRAW_DELTA_COVER.y(), DRAW_DELTA_AIM.y())) * draw * mirror;
                z += (float) Math.toRadians(Mth.lerp(weight, DRAW_DELTA_COVER.z(), DRAW_DELTA_AIM.z())) * draw * mirror;
            }
            return Optional.of(new AdjustmentModifier.PartModifier(new Vec3f(x, y, z), Vec3f.ZERO));
        });
    }

    static void clear() {
        CURRENT.clear();
        PENDING.clear();
        MISSING.clear();
        AIM_WEIGHT.clear();
        DRAW.clear();
        LEFT_WEAPON.clear();
    }

    static void onClientTick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.level == null) {
            CURRENT.clear();
            PENDING.clear();
            AIM_WEIGHT.clear();
            DRAW.clear();
            return;
        }
        CURRENT.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        AIM_WEIGHT.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        DRAW.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        PENDING.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        for (AbstractClientPlayer player : mc.level.players()) {
            UUID uuid = player.getUUID();
            String wanted = wanted(player);
            float weight = AIM_WEIGHT.getOrDefault(uuid, 0F);
            boolean aiming = isAim(wanted);
            if (aiming ? weight < 1 : weight > 0) {
                AIM_WEIGHT.put(uuid, Mth.clamp(weight + (aiming ? 1 : -1) / AIM_PITCH_TICKS, 0F, 1F));
            }
            float draw = DRAW.getOrDefault(uuid, 0F);
            if (isDrawing(player)) {
                HumanoidArm arm = player.getUsedItemHand() == InteractionHand.MAIN_HAND
                        ? player.getMainArm() : player.getMainArm().getOpposite();
                if (arm == HumanoidArm.LEFT) {
                    LEFT_WEAPON.add(uuid);
                } else {
                    LEFT_WEAPON.remove(uuid);
                }
                DRAW.put(uuid, Mth.clamp(player.getTicksUsingItem() / DRAW_TICKS, 0F, 1F));
            } else if (draw > 0) {
                DRAW.put(uuid, Math.max(0F, draw - 1F / RELEASE_TICKS)); // the string snaps back
            }
            if (wanted.equals(CURRENT.getOrDefault(uuid, ""))) {
                PENDING.remove(uuid);
                continue;
            }
            // Entering cover and ending a peek have no arrival drift to wait out; a change of step does.
            String current = CURRENT.getOrDefault(uuid, "");
            if (SETTLING.contains(wanted) && !current.isEmpty() && family(current) == family(wanted)) {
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
            case PEEKING -> aimAnimation(player);
            case IN_COVER -> gait(player);
        };
    }

    /** The peek, or its aiming version (idle or walking) while a bow or crossbow (any ranged weapon) is in hand. */
    private static String aimAnimation(AbstractClientPlayer player) {
        boolean inMainHand = player.getMainHandItem().getItem() instanceof ProjectileWeaponItem;
        if (!inMainHand && !(player.getOffhandItem().getItem() instanceof ProjectileWeaponItem)) {
            return PEEK;
        }
        // The weapon's arm reaches out; for a left-handed player (or a bow in the off hand) that is the left one.
        HumanoidArm arm = inMainHand ? player.getMainArm() : player.getMainArm().getOpposite();
        // Same steps as in cover, "cover_walk" -> "cover_aim_walk".
        String gait = gait(player).substring("cover_".length());
        return AIM_PREFIX + gait + (arm == HumanoidArm.LEFT ? LEFT_HANDED : "");
    }

    /** Steps change within a family only (cover, aim): going to or from the peek and the aim pose is immediate. */
    private static int family(String name) {
        return name.equals(PEEK) ? 1 : isAim(name) ? 2 : 0;
    }

    /** A bow or crossbow is being drawn (the use key held with a ranged weapon). */
    private static boolean isDrawing(AbstractClientPlayer player) {
        return player.isUsingItem() && player.getUseItem().getItem() instanceof ProjectileWeaponItem;
    }

    private static boolean isAim(String name) {
        return name.startsWith(AIM_PREFIX);
    }

    private static boolean isPeek(String name) {
        return name.equals(PEEK) || isAim(name);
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
        if ((isPeek(from) || isPeek(to)) && !(isAim(from) && isAim(to))) {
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
