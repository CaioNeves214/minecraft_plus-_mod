package io.github.caioneves214.stealthcover.network;

import io.github.caioneves214.stealthcover.StealthCover;
import io.netty.buffer.ByteBuf;
import java.util.function.IntFunction;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.ByIdMap;

/**
 * C2S: what the player <em>wants</em> to do. It carries only the intent: the server
 * decides everything (cover face, dash target, hitbox) from its own copy of the
 * player's position and look direction.
 */
public record CoverActionPayload(Action action) implements CustomPacketPayload {
    public enum Action {
        /** Cover key: enter the nearest cover if free, leave it if in cover. */
        TOGGLE_COVER,
        /** Start peeking (top on low cover, corner on tall walls). */
        PEEK_START,
        PEEK_END,
        /** Cover-to-cover dash towards the cover the player is aiming at. */
        DASH,
        /** Walk away from the wall: leave cover. Unlike the toggle it never enters one, so a late or repeated send is harmless. */
        LEAVE_COVER;

        private static final IntFunction<Action> BY_ID =
                ByIdMap.continuous(Action::ordinal, values(), ByIdMap.OutOfBoundsStrategy.ZERO);
        public static final StreamCodec<ByteBuf, Action> STREAM_CODEC =
                ByteBufCodecs.idMapper(BY_ID, Action::ordinal);
    }

    public static final Type<CoverActionPayload> TYPE =
            new Type<>(ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "cover_action"));

    public static final StreamCodec<ByteBuf, CoverActionPayload> STREAM_CODEC =
            Action.STREAM_CODEC.map(CoverActionPayload::new, CoverActionPayload::action);

    @Override
    public Type<? extends CustomPacketPayload> type() {
        return TYPE;
    }
}
