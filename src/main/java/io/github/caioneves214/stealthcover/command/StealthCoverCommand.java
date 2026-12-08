package io.github.caioneves214.stealthcover.command;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverManager;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import java.util.List;
import java.util.Locale;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

/**
 * Debug command for testing the contracts in game (op level 2):
 * <pre>
 * /stealthcover state &lt;none|sliding_to_cover|in_cover|peeking|cover_dash&gt;   force a state on yourself
 * /stealthcover info                                                       print state + real hitbox
 * </pre>
 * Check the hitbox with F3+B.
 */
@EventBusSubscriber(modid = StealthCover.MODID)
public final class StealthCoverCommand {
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
                .then(Commands.literal("info").executes(ctx -> info(ctx.getSource()))));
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
        String msg = String.format(Locale.ROOT, "state=%s normal=%s low=%s ticks=%d | hitbox %.2f x %.2f, eye %.2f | pos %.2f %.2f %.2f | %s",
                data.state(), data.wallNormal(), data.lowCover(), data.stateTicks(),
                player.getBbWidth(), player.getBbHeight(), player.getEyeHeight(),
                player.getX(), player.getY(), player.getZ(), data.track());
        source.sendSuccess(() -> Component.literal(msg), false);
        return 1;
    }
}
