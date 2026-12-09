package io.github.caioneves214.stealthcover.stealth;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.cover.CoverManager;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** Line of sight from a viewer's eye to the player's head, torso and feet. */
public final class MultiPointRaycaster {
    /** Two visible points already give the fastest rate: no need for a third ray. */
    private static final int ENOUGH = 2;
    private static final double FEET_HEIGHT = 0.1;

    private MultiPointRaycaster() {}

    /** Number of visible body points, capped at {@value #ENOUGH}. */
    public static int visiblePoints(LivingEntity viewer, Player player) {
        Vec3 from = viewer.getEyePosition();
        Vec3 pos = player.position();
        int visible = canSee(viewer, from, head(player)) ? 1 : 0;
        if (canSee(viewer, from, pos.add(0, player.getBbHeight() * 0.5, 0))) {
            visible++;
        }
        if (visible < ENOUGH && canSee(viewer, from, pos.add(0, FEET_HEIGHT, 0))) {
            visible++;
        }
        return visible;
    }

    /**
     * The eye position, except when peeking around a tall wall: the hitbox can't lean, so the
     * head is moved past the corner here.
     */
    private static Vec3 head(Player player) {
        Vec3 eye = player.getEyePosition();
        if (ModAttachments.stateOf(player) != CoverState.PEEKING) {
            return eye;
        }
        PlayerCoverData data = ModAttachments.cover(player);
        CoverTrack track = data.track();
        if (data.lowCover() || track == null || !track.atEdge(player.position(), CoverManager.EDGE_TOLERANCE)) {
            return eye;
        }
        return track.vec(track.leanAlong(player.position()), eye.y, track.across(eye));
    }

    private static boolean canSee(LivingEntity viewer, Vec3 from, Vec3 to) {
        return viewer.level().clip(new ClipContext(from, to, ClipContext.Block.VISUAL, ClipContext.Fluid.NONE, viewer))
                .getType() == HitResult.Type.MISS;
    }
}
