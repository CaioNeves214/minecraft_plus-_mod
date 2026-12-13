package io.github.caioneves214.stealthcover.stealth;

import io.github.caioneves214.stealthcover.ModAttachments;
import net.minecraft.world.entity.player.Player;

/**
 * The only definition of "in stealth". Outside it the perception of this mod is off and mobs are vanilla.
 * Used on both sides, so no client classes here.
 */
public final class StealthMode {
    /**
     * Ticks stealth outlives its last sign. Cover consumes the Shift key on the client, so someone leaving cover with
     * it held is, for the server, neither in cover nor sneaking until the key is sent again.
     */
    private static final int GRACE = 10;

    private StealthMode() {}

    /** Right now, without the grace time: Shift held, or any cover state. */
    public static boolean isSneaking(Player player) {
        return player.isShiftKeyDown() || ModAttachments.stateOf(player).isInCover();
    }

    /** Server: the same, with the grace time. */
    public static boolean active(Player player) {
        return isSneaking(player) || player.hasData(ModAttachments.STEALTH_UNTIL)
                && player.level().getGameTime() < player.getData(ModAttachments.STEALTH_UNTIL);
    }

    /** Server, every player tick: renews the grace time. */
    static void track(Player player) {
        if (isSneaking(player)) {
            player.setData(ModAttachments.STEALTH_UNTIL, player.level().getGameTime() + GRACE);
        }
    }
}
