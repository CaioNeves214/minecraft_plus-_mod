package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.CalculateDetachedCameraDistanceEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import org.jetbrains.annotations.Nullable;
import org.joml.Vector3f;

/**
 * Over-the-shoulder camera, switched on and off with a key and switched on by itself when the player enters
 * cover (and off again when the cover ends, unless the player chose the camera by hand). While on it is the
 * third-person back view, closer to the player and shifted to one side. In cover the shoulder is the one away from
 * the wall, so the wall never sits between the camera and the player. Off, the vanilla camera is untouched.
 *
 * <p>The distance goes through a NeoForge event; the lateral shift has no event, so
 * {@code mixin.CameraMixin} calls {@link #shifted} at the end of {@code Camera#setup}. Purely visual: it
 * reads the cover state and never sends anything.
 */
public final class ShoulderCamera {
    /** Distance behind the player, blocks (vanilla third person is 4.0). */
    private static final double DISTANCE = 3.0;
    private static final double DISTANCE_IN_COVER = 2.6;
    /** Sideways shift, blocks. */
    private static final double SHIFT = 0.75;
    private static final double SHIFT_IN_COVER = 0.9;
    /** Share of the remaining distance covered each tick when easing between sides and modes. */
    private static final float EASE = 0.2F;
    /** Below this, the wall is ahead or behind the camera and the shoulder stays where it is. */
    private static final double SIDE_THRESHOLD = 0.35;
    /**
     * Half-size of the probe box for the sideways shift. Smaller than vanilla's 0.1: vanilla can leave the camera
     * 0.1 from a wall, and a bigger box would start inside it.
     */
    private static final double CLIP_MARGIN = 0.04;

    private static boolean enabled;
    /** The mode was switched on by entering cover, so leaving cover switches it off again. */
    private static boolean auto;
    private static boolean wasInCover;
    /** Camera type to go back to when switched off. */
    @Nullable
    private static CameraType before;

    /** +1 right shoulder, -1 left; eased, so the camera glides across when the side flips. */
    private static float side = 1;
    private static float sidePrev = 1;
    private static float sideTarget = 1;
    /** 0 outside cover, 1 in cover; eased. */
    private static float cover;
    private static float coverPrev;

    private ShoulderCamera() {}

    public static boolean active() {
        return enabled;
    }

    static void toggle() {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null) {
            return;
        }
        // A choice made by hand sticks: cover no longer switches the camera for this stay.
        auto = false;
        if (enabled) {
            switchOff(mc);
        } else {
            switchOn(mc);
        }
        player.displayClientMessage(
                Component.translatable(enabled ? "message.stealthcover.shoulder_on" : "message.stealthcover.shoulder_off"),
                true);
        StealthCover.LOGGER.debug("Shoulder camera {}", enabled ? "on" : "off");
    }

    private static void switchOn(Minecraft mc) {
        enabled = true;
        before = mc.options.getCameraType();
        mc.options.setCameraType(CameraType.THIRD_PERSON_BACK);
    }

    /** Leaving the world: give the vanilla camera type back, so the next world doesn't start in it. */
    static void reset() {
        Minecraft mc = Minecraft.getInstance();
        if (enabled) {
            switchOff(mc);
        }
        auto = false;
        wasInCover = false;
        side = sidePrev = sideTarget = 1;
        cover = coverPrev = 0;
    }

    private static void switchOff(Minecraft mc) {
        enabled = false;
        mc.options.setCameraType(before != null ? before : CameraType.FIRST_PERSON);
        before = null;
    }

    static void onClientTick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null) {
            return;
        }
        // Changing the view with F5 ends the mode; it never fights the vanilla key.
        if (enabled && mc.options.getCameraType() != CameraType.THIRD_PERSON_BACK) {
            enabled = false;
            before = null;
            auto = false;
        }
        sidePrev = side;
        coverPrev = cover;
        PlayerCoverData data = ModAttachments.cover(player);
        boolean inCover = data.state().isInCover();
        if (inCover != wasInCover) {
            if (inCover && !enabled) {
                switchOn(mc);
                auto = true;
                StealthCover.LOGGER.debug("Shoulder camera on (entered cover)");
            } else if (!inCover && auto && enabled) {
                switchOff(mc);
                StealthCover.LOGGER.debug("Shoulder camera off (left cover)");
            }
            if (!inCover) {
                auto = false;
            }
            wasInCover = inCover;
        }
        Direction normal = data.wallNormal();
        if (inCover && normal != null) {
            // The wall lies opposite to its face normal; see on which side of the view it is.
            double yaw = Math.toRadians(player.getYRot());
            double wallX = -normal.getStepX();
            double wallZ = -normal.getStepZ();
            double wallToRight = wallX * -Math.cos(yaw) + wallZ * -Math.sin(yaw);
            if (wallToRight > SIDE_THRESHOLD) {
                sideTarget = -1;
            } else if (wallToRight < -SIDE_THRESHOLD) {
                sideTarget = 1;
            }
        } else {
            sideTarget = 1;
        }
        side += (sideTarget - side) * EASE;
        cover += ((inCover ? 1 : 0) - cover) * EASE;
    }

    /** Detached camera distance: closer than vanilla while the mode is on. */
    public static void onDistance(CalculateDetachedCameraDistanceEvent event) {
        if (enabled && event.getCamera().getEntity() == Minecraft.getInstance().player) {
            event.setDistance((float) Mth.lerp(cover, DISTANCE, DISTANCE_IN_COVER));
        }
    }

    /**
     * The camera position moved sideways, shortened where a block is in the way.
     *
     * @param camera position vanilla computed (already at the shoulder distance and clear of blocks)
     * @param left   the camera's left-hand direction
     */
    public static Vec3 shifted(BlockGetter level, Entity entity, Vec3 camera, Vector3f left, float partialTick) {
        if (!enabled || entity != Minecraft.getInstance().player) {
            return camera;
        }
        float t = Mth.clamp(partialTick, 0, 1);
        double amount = Mth.lerp(Mth.lerp(t, coverPrev, cover), SHIFT, SHIFT_IN_COVER) * Mth.lerp(t, sidePrev, side);
        Vec3 delta = new Vec3(-left.x() * amount, -left.y() * amount, -left.z() * amount);
        double length = delta.length();
        if (length < 1.0E-4) {
            return camera;
        }
        // Like vanilla's third person (eight rays from the corners of a small box), but along the shift only:
        // the way back was already cleared by vanilla.
        Vec3 target = camera.add(delta);
        double allowed = length;
        for (int i = 0; i < 8; i++) {
            Vec3 offset = new Vec3(((i & 1) * 2 - 1) * CLIP_MARGIN, ((i >> 1 & 1) * 2 - 1) * CLIP_MARGIN,
                    ((i >> 2 & 1) * 2 - 1) * CLIP_MARGIN);
            HitResult hit = level.clip(new ClipContext(camera.add(offset), target.add(offset),
                    ClipContext.Block.VISUAL, ClipContext.Fluid.NONE, entity));
            if (hit.getType() != HitResult.Type.MISS) {
                allowed = Math.min(allowed, hit.getLocation().distanceTo(camera.add(offset)));
            }
        }
        return camera.add(delta.scale(allowed / length));
    }
}
