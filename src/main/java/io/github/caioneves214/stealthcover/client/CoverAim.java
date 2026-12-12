package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import io.github.caioneves214.stealthcover.network.CoverActionPayload;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.CrossbowItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ProjectileWeaponItem;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.InputEvent;
import net.neoforged.neoforge.network.PacketDistributor;
import org.jetbrains.annotations.Nullable;

/**
 * Aiming is peeking: holding the use key with a bow or crossbow in cover asks the server for the peek, over the top
 * or around the corner, and letting go ends it. There is no separate key to look out. The weapon itself stays vanilla:
 * the string is drawn from the first tick and the shot leaves on release.
 *
 * <p>A loaded crossbow is the exception, since vanilla fires it on the press, while the player is still behind the
 * wall. In cover the press only aims, and the shot leaves on release like a bow's.
 */
final class CoverAim {
    /** Ticks after which the peek, if the server allowed one, has begun; without one the shot leaves from where the player is. */
    private static final int PEEK_STARTS_TICKS = 5;
    /** Longest a shot waits for the player to be out after a short tap. */
    private static final int MAX_WAIT_TICKS = 20;
    /** How close to the end of the step out of a corner counts as out, blocks. */
    private static final double OUT = 0.05;

    /** The server was told the player is aiming. */
    private static boolean aiming;
    /** Hand with the loaded crossbow being held back, until it is fired. */
    @Nullable
    private static InteractionHand heldShot;
    private static int heldTicks;

    private CoverAim() {}

    static void reset() {
        aiming = false;
        heldShot = null;
    }

    /** Runs before vanilla uses the item, for each hand in turn. */
    static void onUse(InputEvent.InteractionKeyMappingTriggered event) {
        LocalPlayer player = Minecraft.getInstance().player;
        if (player == null || !event.isUseItem() || !isLoadedCrossbow(player.getItemInHand(event.getHand()))) {
            return;
        }
        // Once held back it stays so until release, even if the player has left the cover meanwhile.
        if (heldShot == null) {
            if (!ModAttachments.stateOf(player).isInCover()) {
                return;
            }
            heldShot = event.getHand();
            heldTicks = 0;
        }
        event.setSwingHand(false);
        event.setCanceled(true);
    }

    static void onClientTick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null) {
            reset();
            return;
        }
        boolean keyDown = mc.options.keyUse.isDown() && mc.screen == null;
        tickHeldShot(mc, player, keyDown);
        boolean wanted = ModAttachments.stateOf(player).isInCover()
                && (heldShot != null || keyDown && usesRangedWeapon(player));
        if (wanted != aiming) {
            aiming = wanted;
            PacketDistributor.sendToServer(new CoverActionPayload(
                    wanted ? CoverActionPayload.Action.PEEK_START : CoverActionPayload.Action.PEEK_END));
        }
    }

    /** Fires the held crossbow once the key is up and the player is out; runs before the peek is ended. */
    private static void tickHeldShot(Minecraft mc, LocalPlayer player, boolean keyDown) {
        if (heldShot == null) {
            return;
        }
        heldTicks++;
        // Another item, a menu or death: nothing is fired.
        if (!isLoadedCrossbow(player.getItemInHand(heldShot)) || mc.screen != null || !player.isAlive()) {
            heldShot = null;
        } else if (!keyDown && (isOut(player) || heldTicks > MAX_WAIT_TICKS)) {
            InteractionHand hand = heldShot;
            heldShot = null;
            InteractionResult result = mc.gameMode.useItem(player, hand);
            if (result.consumesAction()) {
                mc.gameRenderer.itemInHandRenderer.itemUsed(hand);
            }
        }
    }

    private static boolean isOut(LocalPlayer player) {
        PlayerCoverData data = ModAttachments.cover(player);
        if (data.state() != CoverState.PEEKING) {
            return heldTicks >= PEEK_STARTS_TICKS || !data.state().isInCover();
        }
        CoverTrack track = data.track();
        return data.peekSide() == 0 || track == null
                || Math.abs(track.along(player.position()) - track.leanAlong(data.peekSide())) < OUT;
    }

    /** The use key is working a ranged weapon, or would: an empty bow still looks out, food in the main hand doesn't. */
    private static boolean usesRangedWeapon(LocalPlayer player) {
        ItemStack used = player.isUsingItem() ? player.getUseItem() : player.getMainHandItem();
        return used.getItem() instanceof ProjectileWeaponItem;
    }

    private static boolean isLoadedCrossbow(ItemStack stack) {
        return stack.getItem() instanceof CrossbowItem && CrossbowItem.isCharged(stack);
    }
}
