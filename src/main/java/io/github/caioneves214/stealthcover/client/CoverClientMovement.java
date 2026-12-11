package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.cover.CoverMovementHandler;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import net.minecraft.client.player.Input;
import io.github.caioneves214.stealthcover.network.CoverActionPayload;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.Direction;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.MovementInputUpdateEvent;
import net.neoforged.neoforge.network.PacketDistributor;

/**
 * Moves the local player along the route the server sent. While in cover the keyboard input is
 * consumed here (it only chooses the direction along the wall), so vanilla walking, jumping and
 * sprinting don't apply. The hitbox is never touched.
 */
final class CoverClientMovement {
    /**
     * How squarely the input must point away from the wall to leave cover (1 = straight away). 0.9 is about 26 degrees:
     * S or W alone leaves, but S+A or S+D (a diagonal, 0.71) is read as moving along the wall and doesn't.
     */
    private static final double LEAVE_ALIGNMENT = 0.9;

    /** The player was already steering away from the wall on the previous tick. */
    private static boolean wasLeaving;
    /** IN_COVER has lasted at least one tick, so {@link #wasLeaving} is meaningful. */
    private static boolean tracking;

    private CoverClientMovement() {}

    static void onMovementInput(MovementInputUpdateEvent event) {
        if (!(event.getEntity() instanceof LocalPlayer player) || !ModAttachments.stateOf(player).isInCover()) {
            tracking = false;
            return;
        }
        PlayerCoverData data = ModAttachments.cover(player);
        trackLeaving(player, data, event.getInput());
        CoverTrack track = data.track();
        if (track == null) {
            return; // state forced by the debug command
        }
        Input input = event.getInput();
        Vec3 pos = player.position();
        Vec3 velocity = switch (data.state()) {
            case SLIDING_TO_COVER -> CoverMovementHandler.follow(data, pos, CoverMovementHandler.SLIDE_SPEED);
            case COVER_DASH -> CoverMovementHandler.follow(data, pos, CoverMovementHandler.DASH_SPEED);
            case IN_COVER -> CoverMovementHandler.strafe(track, pos,
                    input.leftImpulse, input.forwardImpulse, player.getYRot());
            // Peeking (aiming) still walks along the wall, slower.
            case PEEKING -> CoverMovementHandler.strafe(track, pos,
                    input.leftImpulse, input.forwardImpulse, player.getYRot(), CoverMovementHandler.AIM_SPEED_SCALE);
            case NONE -> Vec3.ZERO;
        };
        player.setDeltaMovement(velocity.x, player.getDeltaMovement().y, velocity.z);
        player.setSprinting(false);

        input.leftImpulse = 0;
        input.forwardImpulse = 0;
        input.up = input.down = input.left = input.right = false;
        input.jumping = false;
        input.shiftKeyDown = false;
    }

    /**
     * Pressing the key that walks away from the wall (S facing it, W with the back to it) leaves cover. It fires
     * once per press, and a key already held when cover begins doesn't count, so entering never bounces out.
     * Only an intent goes to the server, which decides.
     */
    private static void trackLeaving(LocalPlayer player, PlayerCoverData data, Input input) {
        if (data.state() != CoverState.IN_COVER) {
            tracking = false;
            return;
        }
        boolean leaving = pointsAwayFromWall(player, data.wallNormal(), input.leftImpulse, input.forwardImpulse);
        if (tracking && leaving && !wasLeaving) {
            PacketDistributor.sendToServer(new CoverActionPayload(CoverActionPayload.Action.LEAVE_COVER));
        }
        wasLeaving = leaving;
        tracking = true;
    }

    private static boolean pointsAwayFromWall(LocalPlayer player, Direction normal, float left, float forward) {
        double length = Math.hypot(left, forward);
        if (normal == null || length < 1.0E-3) {
            return false;
        }
        double yaw = Math.toRadians(player.getYRot());
        // Input in world terms: forward is (-sin, cos), left is (cos, sin). The wall lies opposite to its face normal.
        double moveX = forward * -Math.sin(yaw) + left * Math.cos(yaw);
        double moveZ = forward * Math.cos(yaw) + left * Math.sin(yaw);
        double towardWall = (moveX * -normal.getStepX() + moveZ * -normal.getStepZ()) / length;
        return towardWall < -LEAVE_ALIGNMENT;
    }
}
