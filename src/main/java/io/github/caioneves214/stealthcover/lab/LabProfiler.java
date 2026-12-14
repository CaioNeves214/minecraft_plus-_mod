package io.github.caioneves214.stealthcover.lab;

import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.stealth.StealthMode;
import io.github.caioneves214.stealthcover.stealth.VisionSensor;
import java.util.Arrays;
import java.util.Locale;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Mob;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.EntityTickEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import org.jetbrains.annotations.Nullable;

/**
 * Server tick time over a few seconds, and the part of it spent in the mod's per-tick handlers (development only).
 * The handlers are timed from outside, between a first and a last listener of the same events, so the real code runs
 * unchanged; other mods' listeners and the timer itself count too, which makes the result an upper bound.
 */
@EventBusSubscriber(modid = StealthCover.MODID)
final class LabProfiler {
    @Nullable
    private static Run run;

    private LabProfiler() {}

    private static final class Run {
        final CommandSourceStack source;
        final long[] tick;
        final long[] mobs;
        final long[] players;
        int index = -1; // starts with the next whole tick
        int stealthTicks;
        int perceptive;
        int maxPerceptive;
        long tickStart;
        long handlerStart;

        Run(CommandSourceStack source, int ticks) {
            this.source = source;
            tick = new long[ticks];
            mobs = new long[ticks];
            players = new long[ticks];
        }
    }

    static boolean start(CommandSourceStack source, int ticks) {
        if (run != null) {
            return false;
        }
        run = new Run(source, ticks);
        return true;
    }

    @SubscribeEvent(priority = EventPriority.HIGHEST)
    static void onTickStart(ServerTickEvent.Pre event) {
        if (run == null) {
            return;
        }
        if (run.source.getServer() != event.getServer()) {
            run = null; // the world it ran in was closed
            return;
        }
        run.index++;
        run.perceptive = 0;
        run.tickStart = System.nanoTime();
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    static void onTickEnd(ServerTickEvent.Post event) {
        if (run == null || run.index < 0) {
            return;
        }
        run.tick[run.index] = System.nanoTime() - run.tickStart;
        run.maxPerceptive = Math.max(run.maxPerceptive, run.perceptive);
        if (event.getServer().getPlayerList().getPlayers().stream().anyMatch(StealthMode::active)) {
            run.stealthTicks++;
        }
        if (run.index == run.tick.length - 1) {
            Run done = run;
            run = null;
            report(done);
        }
    }

    @SubscribeEvent(priority = EventPriority.HIGHEST)
    static void beforeEntity(EntityTickEvent.Post event) {
        if (measuring() && !event.getEntity().level().isClientSide) {
            if (event.getEntity() instanceof Mob mob && mob.getType().is(VisionSensor.PERCEPTIVE)) {
                run.perceptive++;
            }
            run.handlerStart = System.nanoTime();
        }
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    static void afterEntity(EntityTickEvent.Post event) {
        if (!event.getEntity().level().isClientSide && measuring()) {
            run.mobs[run.index] += System.nanoTime() - run.handlerStart;
        }
    }

    @SubscribeEvent(priority = EventPriority.HIGHEST)
    static void beforePlayer(PlayerTickEvent.Post event) {
        if (event.getEntity() instanceof ServerPlayer && measuring()) {
            run.handlerStart = System.nanoTime();
        }
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    static void afterPlayer(PlayerTickEvent.Post event) {
        if (event.getEntity() instanceof ServerPlayer && measuring()) {
            run.players[run.index] += System.nanoTime() - run.handlerStart;
        }
    }

    private static boolean measuring() {
        return run != null && run.index >= 0;
    }

    private static void report(Run done) {
        long[] mod = new long[done.tick.length];
        Arrays.setAll(mod, i -> done.mobs[i] + done.players[i]);
        String text = String.format(Locale.ROOT, "lab profile: %d ticks, %d perceptive mobs, in stealth %d%% of the time%n"
                        + "MSPT %s%nmod total %s (%.2f%% of the tick)%n  mobs %s%n  players %s",
                done.tick.length, done.maxPerceptive, 100 * done.stealthTicks / done.tick.length,
                stats(done.tick), stats(mod), 100.0 * sum(mod) / sum(done.tick), stats(done.mobs), stats(done.players));
        StealthCover.LOGGER.info(text);
        done.source.sendSuccess(() -> Component.literal(text), false);
    }

    private static String stats(long[] nanos) {
        long[] sorted = nanos.clone();
        Arrays.sort(sorted);
        return String.format(Locale.ROOT, "avg %.3f ms, p95 %.3f, max %.3f", sum(nanos) / 1.0E6 / nanos.length,
                sorted[(int) (sorted.length * 0.95)] / 1.0E6, sorted[sorted.length - 1] / 1.0E6);
    }

    private static long sum(long[] values) {
        return Arrays.stream(values).sum();
    }
}
