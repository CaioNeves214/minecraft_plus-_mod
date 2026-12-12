package io.github.caioneves214.stealthcover.cover;

import java.util.List;
import net.minecraft.core.Direction;
import net.minecraft.world.phys.Vec3;
import org.jetbrains.annotations.Nullable;

/**
 * Cover data attached to every player (NeoForge Data Attachment, not saved to disk:
 * a player always logs in / respawns in {@link CoverState#NONE}).
 * <p>
 * Written only by the server ({@link CoverManager}). Clients receive a copy of the
 * synced fields through {@code CoverStateSyncPayload} and must never change them themselves.
 */
public final class PlayerCoverData {
    // --- synced to clients ---
    private CoverState state = CoverState.NONE;
    /** Normal of the cover face, pointing from the wall towards the player. Null outside cover. */
    @Nullable
    private Direction wallNormal;
    /** Low barricade (top peek allowed) vs tall wall (corner peek only). */
    private boolean lowCover;
    /** Cached wall bounds, so nothing is scanned per tick. Null outside cover (or debug states). */
    @Nullable
    private CoverTrack track;
    /** Waypoints of the slide or dash in progress. */
    private List<Vec3> path = List.of();
    /**
     * Corner the player steps out of while peeking around a tall wall, as the sign on the track's axis: -1 the
     * {@code min} end, +1 the {@code max} end. 0 outside {@link CoverState#PEEKING} and when peeking over the top.
     */
    private int peekSide;

    // --- local to each side ---
    private int waypoint;
    private int stateTicks;
    private long lastActionTick = Long.MIN_VALUE / 2;
    /** Server only: the player is aiming, so the peek resumes by itself when walking brings the player back to a spot that allows it. */
    private boolean peekHeld;
    private int checkedColumn = Integer.MIN_VALUE;
    /** Corner the last peek stepped out of, until the state changes again: the player is still walking back from it. */
    private int returnSide;

    public CoverState state() {
        return state;
    }

    @Nullable
    public Direction wallNormal() {
        return wallNormal;
    }

    public boolean lowCover() {
        return lowCover;
    }

    @Nullable
    public CoverTrack track() {
        return track;
    }

    public List<Vec3> path() {
        return path;
    }

    public int peekSide() {
        return peekSide;
    }

    int returnSide() {
        return returnSide;
    }

    public int waypoint() {
        return waypoint;
    }

    void advanceWaypoint() {
        waypoint++;
    }

    public int stateTicks() {
        return stateTicks;
    }

    void tick() {
        stateTicks++;
    }

    long lastActionTick() {
        return lastActionTick;
    }

    void setLastActionTick(long tick) {
        lastActionTick = tick;
    }

    /** Along-axis block column whose wall was last verified (server). */
    int checkedColumn() {
        return checkedColumn;
    }

    void setCheckedColumn(int column) {
        checkedColumn = column;
    }

    boolean peekHeld() {
        return peekHeld;
    }

    void setPeekHeld(boolean peekHeld) {
        this.peekHeld = peekHeld;
    }

    /** Package-private: only {@link CoverManager} (server) and the client sync handler write state. */
    void set(CoverState state, @Nullable Direction wallNormal, boolean lowCover,
             @Nullable CoverTrack track, List<Vec3> path, int peekSide) {
        if (this.state != state) {
            this.returnSide = state == CoverState.IN_COVER ? this.peekSide : 0;
            this.stateTicks = 0;
            this.waypoint = 0;
            this.checkedColumn = Integer.MIN_VALUE;
        }
        boolean inCover = state.isInCover();
        this.state = state;
        this.wallNormal = inCover ? wallNormal : null;
        this.lowCover = inCover && lowCover;
        this.track = inCover ? track : null;
        this.path = inCover ? List.copyOf(path) : List.of();
        this.peekSide = state == CoverState.PEEKING ? peekSide : 0;
    }

    /** Applies a server snapshot on the client. */
    public void applySync(CoverState state, @Nullable Direction wallNormal, boolean lowCover,
                          @Nullable CoverTrack track, List<Vec3> path, int peekSide) {
        set(state, wallNormal, lowCover, track, path, peekSide);
    }
}
