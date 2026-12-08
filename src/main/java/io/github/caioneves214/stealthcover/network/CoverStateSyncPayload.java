package io.github.caioneves214.stealthcover.network;

import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.netty.buffer.ByteBuf;
import java.util.Optional;
import net.minecraft.core.Direction;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

/**
 * S2C: authoritative cover state of a player. Sent to that player and to every client
 * tracking them, so remote players also get the right hitbox and animation.
 */
public record CoverStateSyncPayload(int entityId, CoverState state, Optional<Direction> wallNormal, boolean lowCover)
        implements CustomPacketPayload {

    public static final Type<CoverStateSyncPayload> TYPE =
            new Type<>(ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "cover_state_sync"));

    public static final StreamCodec<ByteBuf, CoverStateSyncPayload> STREAM_CODEC = StreamCodec.composite(
            ByteBufCodecs.VAR_INT, CoverStateSyncPayload::entityId,
            CoverState.STREAM_CODEC, CoverStateSyncPayload::state,
            ByteBufCodecs.optional(Direction.STREAM_CODEC), CoverStateSyncPayload::wallNormal,
            ByteBufCodecs.BOOL, CoverStateSyncPayload::lowCover,
            CoverStateSyncPayload::new);

    @Override
    public Type<? extends CustomPacketPayload> type() {
        return TYPE;
    }
}
