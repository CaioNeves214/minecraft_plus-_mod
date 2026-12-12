package io.github.caioneves214.stealthcover.cover;

import java.util.List;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;

/**
 * Movement math of the cover system. The client moves the player with it (vanilla player movement
 * is client-simulated); the server checks the result against the same track in
 * {@link CoverManager#tick}.
 */
public final class CoverMovementHandler {
    public static final double SLIDE_SPEED = 0.35;
    public static final double DASH_SPEED = 0.3;
    private static final double STRAFE_SPEED = 0.09;
    private static final double SNAP_SPEED = 0.15;
    /** Stepping out of a corner to peek, and back: about 5 ticks for the whole step. */
    private static final double STEP_SPEED = 0.09;
    private static final double DEAD_ZONE = 0.2;
    /** Share of the walking speed kept while aiming (peeking), so the aim stays steady. */
    public static final double AIM_SPEED_SCALE = 0.5;

    private CoverMovementHandler() {}

    /**
     * Horizontal velocity while in cover: only along the wall, stopping at the corners.
     * The input is taken relative to the view, so "left" is always screen-left.
     *
     * @param left    vanilla strafe impulse (positive = left)
     * @param forward vanilla forward impulse
     * @param yaw     view yaw in degrees
     */
    public static Vec3 strafe(CoverTrack track, Vec3 pos, float left, float forward, float yaw) {
        return strafe(track, pos, left, forward, yaw, 1.0);
    }

    /** As {@link #strafe(CoverTrack, Vec3, float, float, float)}, with the walking speed scaled by {@code speedScale}. */
    public static Vec3 strafe(CoverTrack track, Vec3 pos, float left, float forward, float yaw, double speedScale) {
        double length = Math.hypot(left, forward);
        double amount = 0;
        if (length > 1.0E-4) {
            double sin = Mth.sin(yaw * Mth.DEG_TO_RAD);
            double cos = Mth.cos(yaw * Mth.DEG_TO_RAD);
            Vec3 world = new Vec3(left * cos - forward * sin, 0, forward * cos + left * sin);
            amount = track.along(world) / length;
        }
        double along = track.along(pos);
        double target = Math.abs(amount) < DEAD_ZONE
                ? track.clamp(along)
                : track.clamp(along + amount * STRAFE_SPEED * speedScale);
        // Past the end of the track (back from a corner peek) the player returns at the pace they stepped out.
        return towards(track, pos, target);
    }

    /** Horizontal velocity of a corner peek: out to {@link CoverTrack#leanAlong(int)} and then still, whatever the keys. */
    public static Vec3 stepOut(CoverTrack track, Vec3 pos, int side) {
        return towards(track, pos, track.leanAlong(side));
    }

    private static Vec3 towards(CoverTrack track, Vec3 pos, double targetAlong) {
        return track.vec(
                Mth.clamp(targetAlong - track.along(pos), -STEP_SPEED, STEP_SPEED),
                0,
                Mth.clamp(track.line() - track.across(pos), -SNAP_SPEED, SNAP_SPEED));
    }

    /** Horizontal velocity towards the current waypoint of a slide or dash. Advances the waypoint. */
    public static Vec3 follow(PlayerCoverData data, Vec3 pos, double speed) {
        List<Vec3> path = data.path();
        if (path.isEmpty()) {
            return Vec3.ZERO;
        }
        int index = data.waypoint();
        Vec3 delta = flat(path.get(index).subtract(pos));
        if (delta.length() < speed * 0.5 && index < path.size() - 1) {
            data.advanceWaypoint();
            delta = flat(path.get(index + 1).subtract(pos));
        }
        return delta.length() <= speed ? delta : delta.normalize().scale(speed);
    }

    public static double horizontalDistance(Vec3 a, Vec3 b) {
        return flat(a.subtract(b)).length();
    }

    private static Vec3 flat(Vec3 v) {
        return new Vec3(v.x, 0, v.z);
    }
}
