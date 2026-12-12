package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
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
 * the wall, so the wall never sits between the camera and the player; at the corner of a tall wall it is the one on the
 * corner's side, and peeking around it slides the camera further out. Off, the vanilla camera is untouched.
 *
 * <p>The shoulder is a choice the camera keeps, not something worked out from where the mouse points: it is made when
 * a wall is taken, when the player starts walking the other way along it (the shoulder of the side they walk to) and
 * when a corner peek begins (the side they step out to). Turning the view never changes it, so the player can look
 * around a corner with the mouse without the camera crossing over.
 *
 * <p>The distance goes through a NeoForge event; the lateral shift has no event, so
 * {@code mixin.CameraMixin} calls {@link #shifted} at the end of {@code Camera#setup}. Purely visual: it
 * reads the cover state and never sends anything.
 */
public final class ShoulderCamera {
    /** Distance behind the player, blocks (vanilla third person is 4.0). */
    private static final double DISTANCE = 3.0;
    private static final double DISTANCE_IN_COVER = 2.6;
    private static final double DISTANCE_AT_CORNER = 2.2;
    /** Sideways shift, blocks. */
    private static final double SHIFT = 0.75;
    private static final double SHIFT_IN_COVER = 0.9;
    private static final double SHIFT_AT_CORNER = 1.1;
    /** Share of the remaining distance covered each tick when easing between sides and modes. */
    private static final float EASE = 0.2F;
    /** Below this, the direction asked about is ahead or behind the camera and the shoulder stays where it is. */
    private static final double SIDE_THRESHOLD = 0.35;
    /** Ticks the player must walk the other way along the wall before the camera follows. */
    private static final int WALK_TICKS = 3;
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
    /** 0 outside a corner peek, 1 stepped out; eased. */
    private static float corner;
    private static float cornerPrev;
    /** The wall the shoulder was last chosen for; a different one (a new cover, a dash) chooses again. */
    @Nullable
    private static Direction shoulderWall;
    /** Last direction walked along the wall (-1 or +1 on the track's axis, 0 none yet), and ticks spent walking against it. */
    private static int walkDir;
    private static int againstTicks;
    /** Corner of the peek in progress (0 none), so the shoulder is chosen once when it begins. */
    private static int peekingSide;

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
        corner = cornerPrev = 0;
        shoulderWall = null;
        walkDir = againstTicks = peekingSide = 0;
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
        cornerPrev = corner;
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
        if (inCover) {
            chooseShoulder(player, data);
        } else {
            shoulderWall = null;
            walkDir = againstTicks = peekingSide = 0;
            sideTarget = 1;
        }
        side += (sideTarget - side) * EASE;
        cover += ((inCover ? 1 : 0) - cover) * EASE;
        corner += ((data.peekSide() != 0 ? 1 : 0) - corner) * EASE;
    }

    /**
     * Makes the three choices that move the shoulder (see the class comment); every other tick leaves it as it is.
     * Where the view points only matters at the moment of the choice, to tell which side of the camera a direction is.
     */
    private static void chooseShoulder(LocalPlayer player, PlayerCoverData data) {
        CoverTrack track = data.track();
        Direction normal = data.wallNormal();
        if (track == null || normal == null) {
            return; // state forced by the debug command
        }
        // A new wall: the shoulder away from it, so it never sits between the camera and the player.
        if (normal != shoulderWall) {
            shoulderWall = normal;
            walkDir = againstTicks = 0;
            int away = sideOf(player, -normal.getStepX(), -normal.getStepZ());
            if (away != 0) {
                sideTarget = -away;
            }
        }
        // A corner peek: out to the side the player steps to.
        int peek = data.peekSide();
        if (peek != peekingSide) {
            peekingSide = peek;
            int exit = peek == 0 ? 0 : sideOf(player, track.vec(peek, 0, 0));
            if (exit != 0) {
                sideTarget = exit;
            }
        }
        // Walking along the wall (not stepping out of a corner or back from it): the side the player walks to.
        Vec3 now = player.position();
        Vec3 before = new Vec3(player.xo, player.yo, player.zo);
        double moved = track.along(now) - track.along(before);
        if (data.state() != CoverState.IN_COVER || track.isOutside(now) || track.isOutside(before)
                || Math.abs(moved) < CoverBodyLock.MOVE_SPEED) {
            againstTicks = 0;
            return;
        }
        int dir = moved > 0 ? 1 : -1;
        if (dir == walkDir) {
            againstTicks = 0;
        } else if (++againstTicks >= WALK_TICKS) {
            walkDir = dir;
            againstTicks = 0;
            int toward = sideOf(player, track.vec(dir, 0, 0));
            if (toward != 0) {
                sideTarget = toward;
            }
        }
    }

    private static int sideOf(LocalPlayer player, Vec3 direction) {
        return sideOf(player, direction.x, direction.z);
    }

    /** Which side of the view a horizontal direction is on: +1 right, -1 left, 0 when it is ahead or behind. */
    private static int sideOf(LocalPlayer player, double x, double z) {
        double yaw = Math.toRadians(player.getYRot());
        double toRight = x * -Math.cos(yaw) + z * -Math.sin(yaw);
        return toRight > SIDE_THRESHOLD ? 1 : toRight < -SIDE_THRESHOLD ? -1 : 0;
    }

    /** Detached camera distance: closer than vanilla while the mode is on. */
    public static void onDistance(CalculateDetachedCameraDistanceEvent event) {
        if (enabled && event.getCamera().getEntity() == Minecraft.getInstance().player) {
            float t = Mth.clamp(event.getCamera().getPartialTickTime(), 0, 1);
            event.setDistance((float) Mth.lerp(Mth.lerp(t, cornerPrev, corner),
                    Mth.lerp(Mth.lerp(t, coverPrev, cover), DISTANCE, DISTANCE_IN_COVER), DISTANCE_AT_CORNER));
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
        double amount = Mth.lerp(Mth.lerp(t, cornerPrev, corner),
                Mth.lerp(Mth.lerp(t, coverPrev, cover), SHIFT, SHIFT_IN_COVER), SHIFT_AT_CORNER) * Mth.lerp(t, sidePrev, side);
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
