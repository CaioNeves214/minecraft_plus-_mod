package io.github.caioneves214.stealthcover.cover;

import io.netty.buffer.ByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;

/**
 * The line a player slides on while in cover, cached when the cover is scanned.
 * <p>
 * "Along" is the axis parallel to the wall, "across" the axis of the wall normal.
 *
 * @param alongX true if the wall runs along the X axis (its normal is north/south)
 * @param line   across coordinate of the player's centre when touching the wall
 * @param min    lowest along coordinate of the player's centre (edge lock)
 * @param max    highest along coordinate of the player's centre (edge lock)
 * @param y      feet height
 */
public record CoverTrack(boolean alongX, double line, double min, double max, double y) {

    public static final StreamCodec<ByteBuf, CoverTrack> STREAM_CODEC = StreamCodec.composite(
            ByteBufCodecs.BOOL, CoverTrack::alongX,
            ByteBufCodecs.DOUBLE, CoverTrack::line,
            ByteBufCodecs.DOUBLE, CoverTrack::min,
            ByteBufCodecs.DOUBLE, CoverTrack::max,
            ByteBufCodecs.DOUBLE, CoverTrack::y,
            CoverTrack::new);

    /**
     * From the track's end to the centre of a player leaning out: 0.3 to the corner, 0.15 past it. The single source
     * for the step out of a corner peek, the head the mobs look for and the camera.
     */
    private static final double LEAN = 0.45;
    /** Below this share of the view along the track, a player at both corners (a pillar) looks at neither. */
    private static final double LOOKING_ALONG = 0.1;

    public double along(Vec3 v) {
        return alongX ? v.x : v.z;
    }

    public double across(Vec3 v) {
        return alongX ? v.z : v.x;
    }

    /** Builds a vector from along/across components. */
    public Vec3 vec(double along, double y, double across) {
        return alongX ? new Vec3(along, y, across) : new Vec3(across, y, along);
    }

    public double clamp(double along) {
        return Mth.clamp(along, min, max);
    }

    /** The point of the track closest to {@code pos}. */
    public Vec3 closest(Vec3 pos) {
        return vec(clamp(along(pos)), y, line);
    }

    /** As {@link #closest(Vec3)}, with the track reaching out to the step out of the corner {@code side} (0 = none). */
    public Vec3 closest(Vec3 pos, int side) {
        double low = side < 0 ? leanAlong(-1) : min;
        double high = side > 0 ? leanAlong(1) : max;
        return vec(Mth.clamp(along(pos), low, high), y, line);
    }

    /** Along coordinate of a player leaning out of the corner {@code side}: -1 the {@code min} end, +1 the {@code max} end. */
    public double leanAlong(int side) {
        return side > 0 ? max + LEAN : min - LEAN;
    }

    /** Along coordinate when leaning out of the corner nearest to {@code pos}. */
    public double leanAlong(Vec3 pos) {
        return leanAlong(nearestSide(pos));
    }

    /** The end of the track nearest to {@code pos}: -1 the {@code min} end, +1 the {@code max} end. */
    public int nearestSide(Vec3 pos) {
        double a = along(pos);
        return max - a <= a - min ? 1 : -1;
    }

    /**
     * The corner a player at {@code pos} would lean out of: -1 or +1, 0 when at none. At both the view decides, or the
     * nearest one when the view points at neither. A wall one block wide counts as both corners from end to end, so
     * coming back from one the player can look at the other and step out there.
     */
    public int cornerAt(Vec3 pos, float yaw, double tolerance) {
        double a = along(pos);
        boolean narrow = max - min <= 2 * tolerance;
        boolean low = narrow || a <= min + tolerance;
        boolean high = narrow || a >= max - tolerance;
        if (low && high) {
            double look = along(Vec3.directionFromRotation(0, yaw));
            return Math.abs(look) < LOOKING_ALONG ? nearestSide(pos) : look > 0 ? 1 : -1;
        }
        return low ? -1 : high ? 1 : 0;
    }

    /** True if {@code pos} is past one of the ends (stepping out of a corner, or on the way back). */
    public boolean isOutside(Vec3 pos) {
        double a = along(pos);
        return a < min - 1.0E-3 || a > max + 1.0E-3;
    }
}
