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
 *
 * @param peekSide corner a peek steps out of: see {@code PlayerCoverData#peekSide()}
 */
public record CoverStateSyncPayload(int entityId, CoverState state, Optional<Direction> wallNormal, boolean lowCover,
                                    Optional<CoverTrack> track, List<Vec3> path, int peekSide)
        implements CustomPacketPayload {

    public static final Type<CoverStateSyncPayload> TYPE =
            new Type<>(ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "cover_state_sync"));

    private static final StreamCodec<ByteBuf, Vec3> VEC3 = StreamCodec.composite(
            ByteBufCodecs.DOUBLE, Vec3::x,
            ByteBufCodecs.DOUBLE, Vec3::y,
            ByteBufCodecs.DOUBLE, Vec3::z,
            Vec3::new);

    private static final StreamCodec<ByteBuf, Optional<Direction>> NORMAL = ByteBufCodecs.optional(Direction.STREAM_CODEC);
    private static final StreamCodec<ByteBuf, Optional<CoverTrack>> TRACK = ByteBufCodecs.optional(CoverTrack.STREAM_CODEC);
    private static final StreamCodec<ByteBuf, List<Vec3>> PATH = VEC3.apply(ByteBufCodecs.list(4));

    /** Written by hand: {@code StreamCodec.composite} stops at six fields. */
    public static final StreamCodec<ByteBuf, CoverStateSyncPayload> STREAM_CODEC =
            StreamCodec.ofMember(CoverStateSyncPayload::write, CoverStateSyncPayload::read);

    private void write(ByteBuf buf) {
        ByteBufCodecs.VAR_INT.encode(buf, entityId);
        CoverState.STREAM_CODEC.encode(buf, state);
        NORMAL.encode(buf, wallNormal);
        buf.writeBoolean(lowCover);
        TRACK.encode(buf, track);
        PATH.encode(buf, path);
        buf.writeByte(peekSide);
    }

    private static CoverStateSyncPayload read(ByteBuf buf) {
        return new CoverStateSyncPayload(ByteBufCodecs.VAR_INT.decode(buf), CoverState.STREAM_CODEC.decode(buf),
                NORMAL.decode(buf), buf.readBoolean(), TRACK.decode(buf), PATH.decode(buf), buf.readByte());
    }

    @Override
    public Type<? extends CustomPacketPayload> type() {
        return TYPE;
    }
}
