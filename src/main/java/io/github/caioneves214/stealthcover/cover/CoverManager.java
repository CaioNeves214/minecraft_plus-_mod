package io.github.caioneves214.stealthcover.cover;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.network.CoverActionPayload;
import io.github.caioneves214.stealthcover.network.CoverStateSyncPayload;
import java.util.List;
import java.util.Optional;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.item.ProjectileWeaponItem;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.network.PacketDistributor;
import org.jetbrains.annotations.Nullable;

/**
 * The only writer of the official cover state (server side). Every change goes through
 * {@link #setState}: validate the transition, store, resize the hitbox, sync to clients.
 */
public final class CoverManager {
    /** Minimum ticks between two scans asked by the same player (packet spam guard). */
    private static final int SCAN_COOLDOWN = 4;
    public static final double EDGE_TOLERANCE = 0.25;
    /** Drift from the track that is corrected; beyond {@link #LOST_COVER} the player left it. */
    private static final double MAX_DRIFT = 0.25;
    private static final double LOST_COVER = 1.0;
    private static final double ARRIVED = 0.2;
    private static final int WALL_CHECK_INTERVAL = 10;
    /** Ticks a player has to walk back from a corner peek before being out there counts as drift. */
    private static final int RETURN_TICKS = 20;

    private CoverManager() {}

    /** Entry point for {@link CoverActionPayload} intents. */
    public static void handleAction(ServerPlayer player, CoverActionPayload.Action action) {
        PlayerCoverData data = ModAttachments.cover(player);
        switch (action) {
            case TOGGLE_COVER -> {
                // V never leaves cover: it takes one, or moves to another one from IN_COVER.
                if (data.state() == CoverState.NONE) {
                    enterCover(player, data);
                } else if (data.state() == CoverState.IN_COVER) {
                    switchCover(player, data);
                }
            }
            case PEEK_START -> {
                data.setPeekHeld(true);
                if (data.state() == CoverState.IN_COVER) {
                    tryPeek(player, data);
                }
            }
            case PEEK_END -> {
                data.setPeekHeld(false);
                if (data.state() == CoverState.PEEKING) {
                    changeState(player, data, CoverState.IN_COVER);
                }
            }
            case LEAVE_COVER -> {
                if (data.state() == CoverState.IN_COVER || data.state() == CoverState.PEEKING) {
                    exitCover(player);
                }
            }
        }
    }

    private static void enterCover(ServerPlayer player, PlayerCoverData data) {
        // Cover can only be taken while crouching (Shift held): the same condition that shows the indicator.
        if (!player.isShiftKeyDown() || !canUseCover(player) || !player.onGround() || !takeScanSlot(player, data)) {
            return;
        }
        CoverScanner.Spot spot = CoverScanner.findNearest(player.level(), player.position(), player.getYRot());
        if (spot == null) {
            player.displayClientMessage(Component.translatable("message.stealthcover.no_cover"), true);
            return;
        }
        CoverState entry = entryState(player, spot);
        StealthCover.LOGGER.debug("Cover entry for {}: {} (sprinting={}, distance={})", player.getScoreboardName(),
                entry, player.isSprinting(), CoverMovementHandler.horizontalDistance(player.position(), spot.stand()));
        List<Vec3> path = entry == CoverState.IN_COVER ? List.of() : List.of(spot.stand());
        setState(player, entry, spot.normal(), spot.low(), spot.track(), path, false);
    }

    /** Only a sprint slides. Within the drift tolerated in cover there is nothing to travel. */
    private static CoverState entryState(ServerPlayer player, CoverScanner.Spot spot) {
        if (player.isSprinting()) {
            return CoverState.SLIDING_TO_COVER;
        }
        return CoverMovementHandler.horizontalDistance(player.position(), spot.stand()) <= MAX_DRIFT
                ? CoverState.IN_COVER
                : CoverState.COVER_DASH;
    }

    /**
     * V while already in cover: runs to the other cover the aim points at (the one the indicator shows), from anywhere
     * along the wall and without Shift. With none in reach it only says so; V never leaves the cover.
     */
    private static void switchCover(ServerPlayer player, PlayerCoverData data) {
        CoverTrack track = data.track();
        Direction normal = data.wallNormal();
        if (track == null || normal == null || !takeScanSlot(player, data)) {
            return;
        }
        CoverScanner.Dash dash = CoverScanner.findDash(player.level(), player.position(), player.getYRot(),
                track, normal);
        if (dash == null) {
            player.displayClientMessage(Component.translatable("message.stealthcover.no_dash_target"), true);
            return;
        }
        CoverScanner.Spot spot = dash.spot();
        setState(player, CoverState.COVER_DASH, spot.normal(), spot.low(), spot.track(), dash.path(), false);
    }

    /**
     * Starts a peek where one is possible; only an aimed ranged weapon peeks. Low cover: over the top, anywhere with headroom. Tall wall: only at a corner
     * with room to step out of it; the corner is chosen here and holds until the peek ends.
     *
     * @return true if the player is now peeking
     */
    private static boolean tryPeek(ServerPlayer player, PlayerCoverData data) {
        if (!holdsRangedWeapon(player)) {
            return false;
        }
        CoverTrack track = data.track();
        int side = 0;
        if (!data.lowCover() && track != null) {
            side = track.cornerAt(player.position(), player.getYRot(), EDGE_TOLERANCE);
            if (side == 0 || !CoverScanner.canStepOut(player.level(), track, player.position(), side)) {
                return false;
            }
        }
        return hasHeadroom(player)
                && setState(player, CoverState.PEEKING, data.wallNormal(), data.lowCover(), track, List.of(), side, false);
    }

    /** A peek over the top ends where the wall is too tall for it, any peek where the raised hitbox doesn't fit. */
    private static boolean canKeepPeeking(ServerPlayer player, PlayerCoverData data) {
        boolean overTheTop = data.lowCover() || data.track() == null;
        return (overTheTop || data.peekSide() != 0) && hasHeadroom(player) && holdsRangedWeapon(player);
    }

    private static boolean holdsRangedWeapon(ServerPlayer player) {
        return player.getMainHandItem().getItem() instanceof ProjectileWeaponItem
                || player.getOffhandItem().getItem() instanceof ProjectileWeaponItem;
    }

    private static boolean hasHeadroom(ServerPlayer player) {
        return player.level().noCollision(player,
                CoverState.PEEKING.dimensions().makeBoundingBox(player.position()).deflate(1.0E-6));
    }

    private static boolean takeScanSlot(ServerPlayer player, PlayerCoverData data) {
        long now = player.level().getGameTime();
        if (now - data.lastActionTick() < SCAN_COOLDOWN) {
            return false;
        }
        data.setLastActionTick(now);
        return true;
    }

    private static boolean canUseCover(ServerPlayer player) {
        return player.isAlive() && !player.isSpectator() && !player.isPassenger() && !player.isSleeping()
                && !player.isFallFlying() && !player.getAbilities().flying && !player.isInWater();
    }

    public static void exitCover(ServerPlayer player) {
        setState(player, CoverState.NONE, null, false, null, List.of(), true);
    }

    /** Same wall, new state; a finished slide or dash drops its path. */
    private static void changeState(ServerPlayer player, PlayerCoverData data, CoverState next) {
        setState(player, next, data.wallNormal(), data.lowCover(), data.track(), List.of(), false);
    }

    /** {@link #setState(ServerPlayer, CoverState, Direction, boolean, CoverTrack, List, int, boolean)} with no corner. */
    public static boolean setState(ServerPlayer player, CoverState next, @Nullable Direction wallNormal,
                                   boolean lowCover, @Nullable CoverTrack track, List<Vec3> path, boolean force) {
        return setState(player, next, wallNormal, lowCover, track, path, 0, force);
    }

    /**
     * Changes the official state.
     *
     * @param peekSide the corner a peek steps out of ({@link PlayerCoverData#peekSide()}), 0 for none
     * @param force skip the transition table (admin/debug command, resets)
     * @return true if the state was applied
     */
    private static boolean setState(ServerPlayer player, CoverState next, @Nullable Direction wallNormal,
                                    boolean lowCover, @Nullable CoverTrack track, List<Vec3> path, int peekSide,
                                    boolean force) {
        PlayerCoverData data = ModAttachments.cover(player);
        CoverState current = data.state();
        if (!force && !current.canTransitionTo(next)) {
            StealthCover.LOGGER.debug("Rejected cover transition {} -> {} for {}", current, next, player.getScoreboardName());
            return false;
        }
        data.set(next, wallNormal, lowCover, track, path, peekSide);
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
                Optional.ofNullable(data.wallNormal()), data.lowCover(),
                Optional.ofNullable(data.track()), data.path(), data.peekSide());
    }

    /** Called once per player tick on the server, only while in cover. */
    static void tick(ServerPlayer player) {
        PlayerCoverData data = ModAttachments.cover(player);
        data.tick();
        if (!canUseCover(player) || player.fallDistance > 1.0F) {
            exitCover(player);
            return;
        }
        switch (data.state()) {
            case SLIDING_TO_COVER -> tickMove(player, data, CoverMovementHandler.SLIDE_SPEED);
            case COVER_DASH -> tickMove(player, data, CoverMovementHandler.DASH_SPEED);
            case IN_COVER, PEEKING -> tickInCover(player, data);
            case NONE -> {}
        }
    }

    /** Slide / dash: wait for the client to arrive, with a timeout. */
    private static void tickMove(ServerPlayer player, PlayerCoverData data, double speed) {
        List<Vec3> path = data.path();
        if (path.isEmpty()) {
            return; // forced by the debug command
        }
        Vec3 end = path.get(path.size() - 1);
        double remaining = CoverMovementHandler.horizontalDistance(player.position(), end);
        if (remaining < ARRIVED) {
            changeState(player, data, CoverState.IN_COVER);
            return;
        }
        // Longest possible route is a few blocks beyond the dash range.
        double timeout = (CoverScanner.DASH_RANGE + 3) / speed + 20;
        if (data.state() == CoverState.SLIDING_TO_COVER) {
            timeout = CoverScanner.ENTRY_RADIUS / speed + 20;
        }
        if (data.stateTicks() > timeout) {
            exitCover(player);
        }
    }

    /** Edge lock and wall integrity, from the cached track. */
    private static void tickInCover(ServerPlayer player, PlayerCoverData data) {
        CoverTrack track = data.track();
        Direction normal = data.wallNormal();
        if (track == null || normal == null) {
            return; // forced by the debug command
        }
        Vec3 pos = player.position();
        // A corner peek reaches past the end of the track, and the way back from it takes a few ticks.
        int reach = data.state() == CoverState.PEEKING ? data.peekSide()
                : data.stateTicks() <= RETURN_TICKS ? data.returnSide() : 0;
        Vec3 allowed = track.closest(pos, reach);
        double drift = CoverMovementHandler.horizontalDistance(pos, allowed);
        if (drift > LOST_COVER || Math.abs(pos.y - track.y()) > LOST_COVER) {
            exitCover(player);
            return;
        }
        if (drift > MAX_DRIFT) {
            player.connection.teleport(allowed.x, pos.y, allowed.z, player.getYRot(), player.getXRot());
            return;
        }
        // Walking while peeking: the peek ends where it is no longer possible (a tall wall away from its corner) and
        // resumes, while the player still aims, where it is possible again.
        if (data.state() == CoverState.PEEKING && !canKeepPeeking(player, data)) {
            changeState(player, data, CoverState.IN_COVER);
            return;
        }
        if (data.state() == CoverState.IN_COVER && data.peekHeld() && tryPeek(player, data)) {
            return;
        }
        // Read the wall only when the player reaches another column, or now and then (broken blocks). Outside a corner
        // there is no wall, so it is the column at the end of the track that counts.
        Vec3 onTrack = track.closest(pos);
        int column = Mth.floor(track.along(onTrack));
        if (column == data.checkedColumn() && data.stateTicks() % WALL_CHECK_INTERVAL != 0) {
            return;
        }
        data.setCheckedColumn(column);
        Boolean low = CoverScanner.lowCoverAt(player.level(), track, normal, onTrack);
        if (low == null) {
            exitCover(player);
        } else if (low != data.lowCover()) {
            setState(player, data.state(), normal, low, track, List.of(), data.peekSide(), true);
        }
    }
}
