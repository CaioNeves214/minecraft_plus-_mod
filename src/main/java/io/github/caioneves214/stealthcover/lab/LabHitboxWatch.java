package io.github.caioneves214.stealthcover.lab;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverState;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.server.IntegratedServer;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.ClientTickEvent;

/**
 * Compares the player's hitbox on the client with the server's, every client tick (development only, singleplayer:
 * both sides live in this process). A state change takes a tick or so to cross; what matters is that it never stays
 * different. Every change of the server's hitbox is counted, so a clean result also says how much it covers.
 */
@EventBusSubscriber(modid = StealthCover.MODID, value = Dist.CLIENT)
final class LabHitboxWatch {
    /** Set by the command, on the server thread. */
    static volatile boolean enabled;
    /** Client ticks of difference that can no longer be the trip of the packet. */
    private static final int STUCK = 5;

    private static final Map<CoverState, int[]> CHANGES = new EnumMap<>(CoverState.class); // {changes, late, longest}
    private static boolean running;
    private static CoverState lastState = CoverState.NONE;
    private static float lastHeight;
    private static int streak;
    private static int stuck;

    private LabHitboxWatch() {}

    @SubscribeEvent
    static void onClientTick(ClientTickEvent.Post event) {
        LocalPlayer client = Minecraft.getInstance().player;
        IntegratedServer server = Minecraft.getInstance().getSingleplayerServer();
        ServerPlayer official = client == null || server == null ? null : server.getPlayerList().getPlayer(client.getUUID());
        if (official == null) {
            enabled = false;
            running = false;
            return;
        }
        if (enabled != running) {
            running = enabled;
            if (running) {
                CHANGES.clear();
                lastState = ModAttachments.stateOf(official);
                lastHeight = official.getBbHeight();
                streak = 0;
                stuck = 0;
            } else {
                report(client);
            }
        }
        if (!running) {
            return;
        }
        CoverState state = ModAttachments.stateOf(official);
        float height = official.getBbHeight();
        if (state != lastState || height != lastHeight) {
            CHANGES.computeIfAbsent(state, s -> new int[3])[0]++;
            lastState = state;
            lastHeight = height;
        }
        boolean same = state == ModAttachments.stateOf(client)
                && client.getBbWidth() == official.getBbWidth() && client.getBbHeight() == height
                && client.getEyeHeight() == official.getEyeHeight();
        if (!same) {
            if (++streak == STUCK) {
                stuck++;
                StealthCover.LOGGER.warn("Hitbox out of sync for {} ticks: server {} {} x {}, client {} {} x {}", STUCK,
                        state, official.getBbWidth(), height, ModAttachments.stateOf(client),
                        client.getBbWidth(), client.getBbHeight());
            }
        } else if (streak > 0) {
            int[] change = CHANGES.computeIfAbsent(state, s -> new int[3]);
            change[1]++;
            change[2] = Math.max(change[2], streak);
            streak = 0;
        }
    }

    private static void report(LocalPlayer player) {
        StringBuilder text = new StringBuilder("lab hitbox: ").append(stuck > 0 ? stuck + " STUCK"
                : CHANGES.isEmpty() ? "no change seen" : "in sync");
        CHANGES.forEach((state, change) -> text.append(String.format(Locale.ROOT, "%n  to %s: %d changes, %d late, longest %d ticks",
                state, change[0], change[1], change[2])));
        StealthCover.LOGGER.info(text.toString());
        player.displayClientMessage(Component.literal(text.toString()), false);
    }
}
