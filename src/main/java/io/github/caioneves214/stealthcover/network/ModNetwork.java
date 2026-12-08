package io.github.caioneves214.stealthcover.network;

import io.github.caioneves214.stealthcover.client.ClientPayloadHandler;
import io.github.caioneves214.stealthcover.cover.CoverManager;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.network.registration.PayloadRegistrar;

/** Registers every payload. Bump {@link #PROTOCOL_VERSION} whenever a payload's layout changes. */
public final class ModNetwork {
    public static final String PROTOCOL_VERSION = "2";

    private ModNetwork() {}

    public static void register(RegisterPayloadHandlersEvent event) {
        PayloadRegistrar registrar = event.registrar(PROTOCOL_VERSION);

        registrar.playToServer(CoverActionPayload.TYPE, CoverActionPayload.STREAM_CODEC,
                (payload, context) -> context.enqueueWork(() -> {
                    if (context.player() instanceof ServerPlayer player) {
                        CoverManager.handleAction(player, payload.action());
                    }
                }));

        // Client handlers are called through lambdas so ClientPayloadHandler (which touches
        // client-only classes) is only loaded when a packet actually arrives on a client.
        registrar.playToClient(CoverStateSyncPayload.TYPE, CoverStateSyncPayload.STREAM_CODEC,
                (payload, context) -> context.enqueueWork(() -> ClientPayloadHandler.handleCoverState(payload)));

        registrar.playToClient(SuspicionSyncPayload.TYPE, SuspicionSyncPayload.STREAM_CODEC,
                (payload, context) -> context.enqueueWork(() -> ClientPayloadHandler.handleSuspicion(payload)));
    }
}
