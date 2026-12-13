package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.cover.CoverMovementHandler;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import io.github.caioneves214.stealthcover.network.CoverActionPayload;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.Input;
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

    /** While aiming, the back key leaves unless it points at the wall more squarely than this (about 60 degrees). */
    private static final double BACK_INTO_WALL = 0.5;

    /** The player was already steering away from the wall on the previous tick. */
    private static boolean wasLeaving;
    /** The jump key was already down on the previous tick. */
    private static boolean wasJumping;
    /** The press of the jump key that left cover is still down: it doesn't jump too, the next one does. */
    private static boolean jumpSpent;
    /** State {@link #wasLeaving} and {@link #wasJumping} were read in; another one starts over. NONE when there is nothing to compare with. */
    private static CoverState trackedState = CoverState.NONE;

    private CoverClientMovement() {}

    static void onMovementInput(MovementInputUpdateEvent event) {
        if (!(event.getEntity() instanceof LocalPlayer player) || !ModAttachments.stateOf(player).isInCover()) {
            trackedState = CoverState.NONE;
            jumpPressed(); // presses made outside cover don't count in it
            jumpSpent &= event.getInput().jumping;
            if (jumpSpent) {
                event.getInput().jumping = false;
            }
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
            // Around a corner the player steps out and stands still; over the top they still walk along the wall, slower.
            case PEEKING -> data.peekSide() != 0
                    ? CoverMovementHandler.stepOut(track, pos, data.peekSide())
                    : CoverMovementHandler.strafe(track, pos, input.leftImpulse, input.forwardImpulse,
                            player.getYRot(), CoverMovementHandler.AIM_SPEED_SCALE);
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
     * Pressing the key that walks away from the wall (S facing it, W with the back to it) or jump leaves cover. It fires
     * once per press, and a key already held when cover begins doesn't count, so entering never bounces out.
     * While aiming the view is rarely square to the wall and the player must always be able to step back out of it, so
     * there the back key alone is enough; the weapon stays drawn.
     * Only an intent goes to the server, which decides.
     */
    private static void trackLeaving(LocalPlayer player, PlayerCoverData data, Input input) {
        boolean peeking = data.state() == CoverState.PEEKING;
        if (data.state() != CoverState.IN_COVER && !peeking || data.wallNormal() == null) {
            trackedState = CoverState.NONE;
            jumpPressed();
            return;
        }
        double toward = towardWall(player, data.wallNormal(), input.leftImpulse, input.forwardImpulse);
        boolean leaving = toward < -LEAVE_ALIGNMENT
                || peeking && input.forwardImpulse < 0 && toward < BACK_INTO_WALL;
        boolean jumping = input.jumping;
        boolean jumped = (jumpPressed() || jumping) && !wasJumping;
        if (trackedState == data.state() && (leaving && !wasLeaving || jumped)) {
            jumpSpent = jumping;
            PacketDistributor.sendToServer(new CoverActionPayload(CoverActionPayload.Action.LEAVE_COVER));
        }
        wasLeaving = leaving;
        wasJumping = jumping;
        trackedState = data.state();
    }

    /** The jump key was pressed since the last call, even if it was let go within the tick (a quick tap). */
    private static boolean jumpPressed() {
        boolean pressed = false;
        while (Minecraft.getInstance().options.keyJump.consumeClick()) {
            pressed = true;
        }
        return pressed;
    }

    /** How squarely the input points at the wall: 1 straight at it, -1 straight away, 0 along it or no input. */
    private static double towardWall(LocalPlayer player, Direction normal, float left, float forward) {
        double length = Math.hypot(left, forward);
        if (length < 1.0E-3) {
            return 0;
        }
        double yaw = Math.toRadians(player.getYRot());
        // Input in world terms: forward is (-sin, cos), left is (cos, sin). The wall lies opposite to its face normal.
        double moveX = forward * -Math.sin(yaw) + left * Math.cos(yaw);
        double moveZ = forward * Math.cos(yaw) + left * Math.sin(yaw);
        return (moveX * -normal.getStepX() + moveZ * -normal.getStepZ()) / length;
    }
}
