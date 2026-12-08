package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.cover.CoverMovementHandler;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import net.minecraft.client.player.Input;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.MovementInputUpdateEvent;

/**
 * Moves the local player along the route the server sent. While in cover the keyboard input is
 * consumed here (it only chooses the direction along the wall), so vanilla walking, jumping and
 * sprinting don't apply. The hitbox is never touched.
 */
final class CoverClientMovement {
    private CoverClientMovement() {}

    static void onMovementInput(MovementInputUpdateEvent event) {
        if (!(event.getEntity() instanceof LocalPlayer player) || !ModAttachments.stateOf(player).isInCover()) {
            return;
        }
        PlayerCoverData data = ModAttachments.cover(player);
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
            // Peeking holds position.
            case PEEKING -> CoverMovementHandler.strafe(track, pos, 0, 0, player.getYRot());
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
}
