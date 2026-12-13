package io.github.caioneves214.stealthcover.network;

import io.github.caioneves214.stealthcover.StealthCover;
import io.netty.buffer.ByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

/**
 * S2C: how close a mob is to detecting this player ({@code detectionLevel}, 0..1), for the
 * suspicion HUD, and whether it sees them right now ({@code seen}: the arrow follows the mob only then,
 * otherwise it stays where the mob last saw the player, so the HUD never shows enemies through walls).
 * Sent only to the observed player, and only when the value changes
 * meaningfully (the server computes it every 3–5 ticks, never per tick).
 */
public record SuspicionSyncPayload(int mobId, float level, boolean seen) implements CustomPacketPayload {

    public static final Type<SuspicionSyncPayload> TYPE =
            new Type<>(ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "suspicion_sync"));

    public static final StreamCodec<ByteBuf, SuspicionSyncPayload> STREAM_CODEC = StreamCodec.composite(
            ByteBufCodecs.VAR_INT, SuspicionSyncPayload::mobId,
            ByteBufCodecs.FLOAT, SuspicionSyncPayload::level,
            ByteBufCodecs.BOOL, SuspicionSyncPayload::seen,
            SuspicionSyncPayload::new);

    @Override
    public Type<? extends CustomPacketPayload> type() {
        return TYPE;
    }
}
