package io.github.caioneves214.stealthcover.cover;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.network.CoverActionPayload;
import io.github.caioneves214.stealthcover.network.CoverStateSyncPayload;
import java.util.Optional;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.network.PacketDistributor;
import org.jetbrains.annotations.Nullable;

/**
 * The only writer of the official cover state (server side). Every change goes through
 * {@link #setState}: validate the transition, store, resize the hitbox, sync to clients.
 */
public final class CoverManager {
    private CoverManager() {}

    /** Entry point for {@link CoverActionPayload} intents. */
    public static void handleAction(ServerPlayer player, CoverActionPayload.Action action) {
        PlayerCoverData data = ModAttachments.cover(player);
        switch (action) {
            case TOGGLE_COVER -> {
                if (data.state().isInCover()) {
                    exitCover(player);
                } else {
                    // Etapa 2: CoverScanner finds the face (radius 3.5) and starts SLIDING_TO_COVER.
                    StealthCover.LOGGER.debug("TOGGLE_COVER from {}: cover scanning not implemented yet", player.getScoreboardName());
                }
            }
            case PEEK_START -> {
                if (data.state() == CoverState.IN_COVER) {
                    setState(player, CoverState.PEEKING, data.wallNormal(), data.lowCover(), data.anchor(), false);
                }
            }
            case PEEK_END -> {
                if (data.state() == CoverState.PEEKING) {
                    setState(player, CoverState.IN_COVER, data.wallNormal(), data.lowCover(), data.anchor(), false);
                }
            }
            case DASH -> {
                // Etapa 2: find the aimed cover (≤7 blocks) and start COVER_DASH.
                StealthCover.LOGGER.debug("DASH from {}: cover-to-cover dash not implemented yet", player.getScoreboardName());
            }
        }
    }

    public static void exitCover(ServerPlayer player) {
        setState(player, CoverState.NONE, null, false, null, true);
    }

    /**
     * Changes the official state.
     *
     * @param force skip the transition table (admin/debug command, resets)
     * @return true if the state was applied
     */
    public static boolean setState(ServerPlayer player, CoverState next, @Nullable Direction wallNormal,
                                   boolean lowCover, @Nullable BlockPos anchor, boolean force) {
        PlayerCoverData data = ModAttachments.cover(player);
        CoverState current = data.state();
        if (!force && !current.canTransitionTo(next)) {
            StealthCover.LOGGER.debug("Rejected cover transition {} -> {} for {}", current, next, player.getScoreboardName());
            return false;
        }
        data.set(next, wallNormal, lowCover, anchor);
        player.refreshDimensions();
        sync(player);
        return true;
    }

    /** Sends the player's state to themselves and to every client tracking them. */
    public static void sync(ServerPlayer player) {
        PacketDistributor.sendToPlayersTrackingEntityAndSelf(player, snapshot(player));
    }

    /** Sends {@code target}'s state to one client (e.g. a player that just started tracking it). */
    public static void syncTo(ServerPlayer target, ServerPlayer receiver) {
        PacketDistributor.sendToPlayer(receiver, snapshot(target));
    }

    private static CoverStateSyncPayload snapshot(ServerPlayer player) {
        PlayerCoverData data = ModAttachments.cover(player);
        return new CoverStateSyncPayload(player.getId(), data.state(),
                Optional.ofNullable(data.wallNormal()), data.lowCover());
    }

    /** Called once per player tick on the server, only while in cover. */
    static void tick(ServerPlayer player) {
        ModAttachments.cover(player).tick();
    }
}
