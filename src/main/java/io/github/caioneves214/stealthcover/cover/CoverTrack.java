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

    /** From the track's end to the head of a player leaning out: 0.3 to the corner, 0.15 past it. */
    private static final double LEAN = 0.45;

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

    /** Along coordinate of the head when leaning out of the corner nearest to {@code pos}. */
    public double leanAlong(Vec3 pos) {
        double a = along(pos);
        return max - a <= a - min ? max + LEAN : min - LEAN;
    }

    /** True if {@code pos} is at one of the corners of the cover. */
    public boolean atEdge(Vec3 pos, double tolerance) {
        double a = along(pos);
        return a <= min + tolerance || a >= max - tolerance;
    }
}
