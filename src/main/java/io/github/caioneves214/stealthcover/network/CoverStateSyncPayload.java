package io.github.caioneves214.stealthcover.network;

import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.netty.buffer.ByteBuf;
import java.util.List;
import java.util.Optional;
import net.minecraft.core.Direction;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.phys.Vec3;

/**
 * S2C: authoritative cover state of a player. Sent to that player and to every client
 * tracking them, so remote players also get the right hitbox and animation.
 */
public record CoverStateSyncPayload(int entityId, CoverState state, Optional<Direction> wallNormal, boolean lowCover,
                                    Optional<CoverTrack> track, List<Vec3> path)
        implements CustomPacketPayload {

    public static final Type<CoverStateSyncPayload> TYPE =
            new Type<>(ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "cover_state_sync"));

    private static final StreamCodec<ByteBuf, Vec3> VEC3 = StreamCodec.composite(
            ByteBufCodecs.DOUBLE, Vec3::x,
            ByteBufCodecs.DOUBLE, Vec3::y,
            ByteBufCodecs.DOUBLE, Vec3::z,
            Vec3::new);

    public static final StreamCodec<ByteBuf, CoverStateSyncPayload> STREAM_CODEC = StreamCodec.composite(
            ByteBufCodecs.VAR_INT, CoverStateSyncPayload::entityId,
            CoverState.STREAM_CODEC, CoverStateSyncPayload::state,
            ByteBufCodecs.optional(Direction.STREAM_CODEC), CoverStateSyncPayload::wallNormal,
            ByteBufCodecs.BOOL, CoverStateSyncPayload::lowCover,
            ByteBufCodecs.optional(CoverTrack.STREAM_CODEC), CoverStateSyncPayload::track,
            VEC3.apply(ByteBufCodecs.list(4)), CoverStateSyncPayload::path,
            CoverStateSyncPayload::new);

    @Override
    public Type<? extends CustomPacketPayload> type() {
        return TYPE;
    }
}
