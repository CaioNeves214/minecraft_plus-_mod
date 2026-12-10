package io.github.caioneves214.stealthcover.cover;

import io.netty.buffer.ByteBuf;
import java.util.EnumSet;
import java.util.Set;
import java.util.function.IntFunction;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.util.ByIdMap;
import net.minecraft.world.entity.EntityDimensions;
import org.jetbrains.annotations.Nullable;

/**
 * Official cover state of a player. The server owns it and syncs it to clients.
 * Each state carries the hitbox the server enforces (null = vanilla dimensions).
 */
public enum CoverState {
    /** Free movement, vanilla hitbox. */
    NONE(null),
    /** Fast slide towards the detected cover face. */
    SLIDING_TO_COVER(EntityDimensions.scalable(0.6F, 1.0F).withEyeHeight(0.85F)),
    /** Crouched against the face, moving parallel to the wall. */
    IN_COVER(EntityDimensions.scalable(0.6F, 1.0F).withEyeHeight(0.85F)),
    /** Partially raised (top) or leaning out (corner) to look. */
    PEEKING(EntityDimensions.scalable(0.6F, 1.5F).withEyeHeight(1.27F)),
    /** Low run to a target cover: from the current one (dash), or on foot into the first one. */
    COVER_DASH(EntityDimensions.scalable(0.6F, 1.0F).withEyeHeight(0.85F));

    private static final IntFunction<CoverState> BY_ID =
            ByIdMap.continuous(CoverState::ordinal, values(), ByIdMap.OutOfBoundsStrategy.ZERO);
    public static final StreamCodec<ByteBuf, CoverState> STREAM_CODEC =
            ByteBufCodecs.idMapper(BY_ID, CoverState::ordinal);

    @Nullable
    private final EntityDimensions dimensions;

    CoverState(@Nullable EntityDimensions dimensions) {
        this.dimensions = dimensions;
    }

    /** Hitbox to enforce in this state, or null to keep the vanilla (pose-based) one. */
    @Nullable
    public EntityDimensions dimensions() {
        return dimensions;
    }

    public boolean isInCover() {
        return this != NONE;
    }

    /** Legal transitions of the state machine. Leaving cover (to NONE) is always allowed. */
    public boolean canTransitionTo(CoverState next) {
        return next == NONE || allowedNext().contains(next);
    }

    private Set<CoverState> allowedNext() {
        return switch (this) {
            // Sprinting slides in, otherwise a low run; a player already at the wall just crouches.
            case NONE -> EnumSet.of(SLIDING_TO_COVER, COVER_DASH, IN_COVER);
            case SLIDING_TO_COVER -> EnumSet.of(IN_COVER);
            case IN_COVER -> EnumSet.of(PEEKING, COVER_DASH);
            case PEEKING -> EnumSet.of(IN_COVER);
            case COVER_DASH -> EnumSet.of(IN_COVER);
        };
    }
}
