package io.github.caioneves214.stealthcover.lab;

import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import io.github.caioneves214.stealthcover.StealthCover;
import java.util.Locale;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

/**
 * Test lab commands (op level 2, development only: the package is left out of the jar):
 * <pre>
 * /stealthcover lab build               build or rebuild the lab with 5 mobs, and go there
 * /stealthcover lab go &lt;station&gt;        stand in front of a station
 * /stealthcover lab mobs &lt;0-200&gt;        replace the mobs
 * /stealthcover lab profile [seconds]   tick time and the mod's share of it
 * /stealthcover lab hitbox              start / stop comparing the client's hitbox with the server's
 * /stealthcover lab clear               remove everything
 * </pre>
 */
@EventBusSubscriber(modid = StealthCover.MODID)
final class LabCommand {
    private static final int DEFAULT_MOBS = 5;
    private static final int DEFAULT_SECONDS = 10;

    private LabCommand() {}

    @SubscribeEvent
    static void onRegisterCommands(RegisterCommandsEvent event) {
        LiteralArgumentBuilder<CommandSourceStack> go = Commands.literal("go");
        for (LabStation station : LabStation.values()) {
            go.then(Commands.literal(station.name().toLowerCase(Locale.ROOT)).executes(ctx -> {
                Lab.go(ctx.getSource().getPlayerOrException(), level(ctx), station);
                return 1;
            }));
        }
        LiteralArgumentBuilder<CommandSourceStack> lab = Commands.literal("lab")
                .then(Commands.literal("build").executes(LabCommand::build))
                .then(go)
                .then(Commands.literal("mobs").then(Commands.argument("count", IntegerArgumentType.integer(0, 200))
                        .executes(ctx -> mobs(ctx, IntegerArgumentType.getInteger(ctx, "count")))))
                .then(Commands.literal("profile").executes(ctx -> profile(ctx, DEFAULT_SECONDS))
                        .then(Commands.argument("seconds", IntegerArgumentType.integer(1, 120))
                                .executes(ctx -> profile(ctx, IntegerArgumentType.getInteger(ctx, "seconds")))))
                .then(Commands.literal("hitbox").executes(LabCommand::hitbox))
                .then(Commands.literal("clear").executes(ctx -> {
                    Lab.clear(level(ctx));
                    return say(ctx, "lab removed");
                }));
        // Same root as command.StealthCoverCommand: Brigadier merges both trees.
        event.getDispatcher().register(Commands.literal(StealthCover.MODID).requires(src -> src.hasPermission(2)).then(lab));
    }

    private static int build(CommandContext<CommandSourceStack> ctx) throws CommandSyntaxException {
        ServerLevel level = level(ctx);
        Lab.build(level);
        Lab.go(ctx.getSource().getPlayerOrException(), level, LabStation.LOW);
        return mobs(ctx, DEFAULT_MOBS);
    }

    private static int mobs(CommandContext<CommandSourceStack> ctx, int count) {
        int spawned = Lab.spawnMobs(level(ctx), count);
        return say(ctx, "lab mobs: " + spawned + (spawned < count ? " of " + count + " (peaceful?)" : ""));
    }

    private static int profile(CommandContext<CommandSourceStack> ctx, int seconds) {
        boolean started = LabProfiler.start(ctx.getSource(), seconds * 20);
        return say(ctx, started ? "lab profile: measuring for " + seconds + " s" : "lab profile: already measuring");
    }

    private static int hitbox(CommandContext<CommandSourceStack> ctx) {
        if (ctx.getSource().getServer().isDedicatedServer()) {
            return say(ctx, "lab hitbox: singleplayer only");
        }
        LabHitboxWatch.enabled = !LabHitboxWatch.enabled;
        return say(ctx, "lab hitbox: " + (LabHitboxWatch.enabled ? "comparing, run it again for the result" : "done"));
    }

    private static ServerLevel level(CommandContext<CommandSourceStack> ctx) {
        return ctx.getSource().getServer().overworld();
    }

    private static int say(CommandContext<CommandSourceStack> ctx, String text) {
        ctx.getSource().sendSuccess(() -> Component.literal(text), false);
        return 1;
    }
}
