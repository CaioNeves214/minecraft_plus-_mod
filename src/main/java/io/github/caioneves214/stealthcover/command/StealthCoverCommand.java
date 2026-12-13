package io.github.caioneves214.stealthcover.command;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverManager;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import io.github.caioneves214.stealthcover.stealth.StealthMode;
import io.github.caioneves214.stealthcover.stealth.SuspicionTracker;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Mob;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/**
 * Debug command for testing the contracts in game (op level 2):
 * <pre>
 * /stealthcover state &lt;none|sliding_to_cover|in_cover|peeking|cover_dash&gt;   force a state on yourself
 * /stealthcover info                                                       print state + real hitbox
 * /stealthcover suspicion                                                  toggle a live detection readout
 * </pre>
 * Check the hitbox with F3+B.
 */
@EventBusSubscriber(modid = StealthCover.MODID)
public final class StealthCoverCommand {
    /** Players with the detection readout on (debug, forgotten on restart). */
    private static final Set<UUID> WATCHING = new HashSet<>();

    private StealthCoverCommand() {}

    @SubscribeEvent
    static void onRegisterCommands(RegisterCommandsEvent event) {
        LiteralArgumentBuilder<CommandSourceStack> state = Commands.literal("state");
        for (CoverState s : CoverState.values()) {
            state.then(Commands.literal(s.name().toLowerCase(Locale.ROOT))
                    .executes(ctx -> forceState(ctx.getSource(), s)));
        }
        event.getDispatcher().register(Commands.literal(StealthCover.MODID)
                .requires(src -> src.hasPermission(2))
                .then(state)
                .then(Commands.literal("info").executes(ctx -> info(ctx.getSource())))
                .then(Commands.literal("suspicion").executes(ctx -> toggleSuspicion(ctx.getSource()))));
    }

    private static int toggleSuspicion(CommandSourceStack source) throws CommandSyntaxException {
        UUID id = source.getPlayerOrException().getUUID();
        boolean on = WATCHING.add(id);
        if (!on) {
            WATCHING.remove(id);
        }
        source.sendSuccess(() -> Component.literal("suspicion readout " + (on ? "on" : "off")), false);
        return 1;
    }

    /** Action bar: every nearby mob that currently suspects this player. */
    @SubscribeEvent
    static void onPlayerTick(PlayerTickEvent.Post event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || player.tickCount % 4 != 0
                || !WATCHING.contains(player.getUUID())) {
            return;
        }
        if (!StealthMode.active(player)) {
            player.displayClientMessage(Component.literal("vanilla (not in stealth)"), true);
            return;
        }
        StringBuilder text = new StringBuilder();
        for (Mob mob : player.level().getEntitiesOfClass(Mob.class, player.getBoundingBox().inflate(32),
                m -> m.hasData(ModAttachments.SUSPICION))) {
            SuspicionTracker.Entry entry = mob.getData(ModAttachments.SUSPICION).get(player.getUUID());
            if (entry != null) {
                text.append(String.format(Locale.ROOT, "%s %d%% (%d pt)%s  ", mob.getName().getString(),
                        Math.round(entry.level() * 100), entry.visiblePoints(), entry.engaged() ? " !" : ""));
            }
        }
        player.displayClientMessage(Component.literal(text.isEmpty() ? "unseen" : text.toString().strip()), true);
    }

    private static int forceState(CommandSourceStack source, CoverState state) throws CommandSyntaxException {
        ServerPlayer player = source.getPlayerOrException();
        // Debug only: pretend the wall is behind the player's back.
        Direction normal = state.isInCover() ? player.getDirection() : null;
        // No track: forced states don't restrict movement.
        CoverManager.setState(player, state, normal, true, null, List.of(), true);
        return info(source);
    }

    private static int info(CommandSourceStack source) throws CommandSyntaxException {
        ServerPlayer player = source.getPlayerOrException();
        PlayerCoverData data = ModAttachments.cover(player);
        String msg = String.format(Locale.ROOT, "state=%s normal=%s low=%s corner=%d ticks=%d | hitbox %.2f x %.2f, eye %.2f | pos %.2f %.2f %.2f | %s",
                data.state(), data.wallNormal(), data.lowCover(), data.peekSide(), data.stateTicks(),
                player.getBbWidth(), player.getBbHeight(), player.getEyeHeight(),
                player.getX(), player.getY(), player.getZ(), data.track());
        source.sendSuccess(() -> Component.literal(msg), false);
        return 1;
    }
}
