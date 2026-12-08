package io.github.caioneves214.stealthcover.cover;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import org.jetbrains.annotations.Nullable;

/**
 * Cover data attached to every player (NeoForge Data Attachment, not saved to disk:
 * a player always logs in / respawns in {@link CoverState#NONE}).
 * <p>
 * Written only by the server ({@link CoverManager}). Clients receive a copy of the
 * synced fields through {@code CoverStateSyncPayload} and must never change it themselves.
 */
public final class PlayerCoverData {
    // --- synced to clients ---
    private CoverState state = CoverState.NONE;
    /** Normal of the cover face, pointing from the wall towards the player. Null outside cover. */
    @Nullable
    private Direction wallNormal;
    /** Low barricade (top peek allowed) vs tall wall (corner peek only). */
    private boolean lowCover;

    // --- server only (cached on cover entry so nothing is scanned per tick) ---
    @Nullable
    private BlockPos anchor;
    private int stateTicks;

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
    public BlockPos anchor() {
        return anchor;
    }

    public int stateTicks() {
        return stateTicks;
    }

    void tick() {
        stateTicks++;
    }

    /** Package-private: only {@link CoverManager} (server) and the client sync handler write state. */
    void set(CoverState state, @Nullable Direction wallNormal, boolean lowCover, @Nullable BlockPos anchor) {
        if (this.state != state) {
            this.stateTicks = 0;
        }
        this.state = state;
        this.wallNormal = state.isInCover() ? wallNormal : null;
        this.lowCover = state.isInCover() && lowCover;
        this.anchor = state.isInCover() ? anchor : null;
    }

    /** Applies a server snapshot on the client (anchor is server-only). */
    public void applySync(CoverState state, @Nullable Direction wallNormal, boolean lowCover) {
        set(state, wallNormal, lowCover, null);
    }
}
