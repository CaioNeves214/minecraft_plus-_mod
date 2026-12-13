package io.github.caioneves214.stealthcover.stealth;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;
import org.jetbrains.annotations.Nullable;

/**
 * What one mob knows about each player: {@code detectionLevel} from 0 to 1 (server only).
 * A mob becomes engaged when the level fills up and stays so until it drains to zero.
 */
public final class SuspicionTracker {
    private static final float DECAY = 0.02F;
    private static final float SLOW_FILL = 0.01F;
    private static final float FAST_FILL = 0.05F;
    private static final float DARK_FACTOR = 0.3F;
    /** Blocks per tick: below is standing still, above is sprinting or dashing. */
    private static final double STILL_SPEED = 0.02;
    private static final double RUN_SPEED = 0.25;
    /** Up to this many blocks a mob notices at full speed; beyond it, one more second per this many blocks. */
    public static final double FULL_SPEED_DISTANCE = 4;

    /** Mutable record of one observed player. */
    public static final class Entry {
        float level;
        boolean engaged;
        /** Last "this mob sees you now" flag sent to the observed client. */
        boolean sentSeen;
        int visiblePoints;
        /** Last level sent to the observed client. */
        float sent;
        @Nullable
        Vec3 lastPos;

        public float level() {
            return level;
        }

        public boolean engaged() {
            return engaged;
        }

        public int visiblePoints() {
            return visiblePoints;
        }

        void add(float delta) {
            level = Mth.clamp(level + delta, 0, 1);
            // Absorb float error so that N equal steps really reach the ends.
            if (level > 0.999F) {
                level = 1;
                engaged = true;
            } else if (level < 0.001F) {
                level = 0;
                engaged = false;
            }
        }
    }

    private final Map<UUID, Entry> entries = new HashMap<>();

    @Nullable
    public Entry get(UUID player) {
        return entries.get(player);
    }

    Entry getOrCreate(UUID player) {
        return entries.computeIfAbsent(player, id -> new Entry());
    }

    Map<UUID, Entry> entries() {
        return entries;
    }

    /**
     * Change of the detection level per tick.
     *
     * @param visiblePoints body points the mob sees (0, 1, or 2 meaning "two or more")
     * @param light         light level at the player's head, 0..15
     * @param speed         horizontal speed of the player, blocks per tick
     * @param distance      blocks between the mob and the player: the farther, the slower it notices
     */
    public static float ratePerTick(int visiblePoints, int light, double speed, double distance) {
        if (visiblePoints <= 0) {
            return -DECAY;
        }
        float motion = speed > RUN_SPEED ? 1.5F : speed < STILL_SPEED ? 0.75F : 1.0F;
        float near = distanceFactor(distance);
        if (visiblePoints == 1) {
            return SLOW_FILL * Mth.lerp(light / 15.0F, DARK_FACTOR, 1.0F) * motion * near;
        }
        return FAST_FILL * motion * near;
    }

    /** 1 up to {@link #FULL_SPEED_DISTANCE} blocks, then falling as 1/distance (8 blocks take twice as long). */
    public static float distanceFactor(double distance) {
        return distance <= FULL_SPEED_DISTANCE ? 1F : (float) (FULL_SPEED_DISTANCE / distance);
    }
}
