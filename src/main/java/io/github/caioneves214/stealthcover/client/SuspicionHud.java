package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.math.Axis;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.stealth.StealthMode;
import io.github.caioneves214.stealthcover.stealth.VisionSensor;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.ints.IntOpenHashSet;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterGuiLayersEvent;
import net.neoforged.neoforge.client.gui.VanillaGuiLayers;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * While in stealth (Shift held, or in cover), a ring around the crosshair with one arrow per enemy that is noticing the
 * player, pointing the way the enemy is: yellow filling the grey arrow while it grows suspicious, red once it has
 * seen the player. Only enemies that see the player get an arrow, so the ring cannot be used to spot them through
 * walls; when an enemy stops seeing the player, its arrow stays pointing where it last saw them. Purely visual:
 * nothing is sent to the server, the levels and the "sees you" flag come from the {@code SuspicionSyncPayload} the
 * server already sends.
 *
 * <p>First version, to be tuned: every number the player may want changed is a constant below.
 */
public final class SuspicionHud {
    private static final ResourceLocation LAYER = ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "suspicion_hud");
    /** The ring, pre-drawn in three sizes so it is never stretched; the one closest to RADIUS is used. */
    private static final Ring[] RINGS = {
            new Ring(texture("stealth_ring_small"), 118, 57),
            new Ring(texture("stealth_ring_medium"), 162, 79),
            new Ring(texture("stealth_ring_large"), 230, 113)};
    /** Arrow sprites: [state][direction]. State 0 is calm, 1..4 the yellow fill growing from the base, 5 spotted (red). */
    private static final ResourceLocation[][] ARROWS = loadArrows();
    private static final int FILL_STEPS = 4;
    private static final int SPOTTED_STATE = FILL_STEPS + 1;
    /** Directions drawn per turn; frame i points i * 22.5 degrees clockwise from up. */
    private static final int DIRECTIONS = 16;

    private static final int MAX_MARKERS = 8;
    /** Wanted radius of the ring, as a fraction of the GUI height; the closest of RINGS is drawn. */
    private static final float RADIUS = 0.22F;
    /** Whole-number scale of the ring and arrow sprites on the GUI: they are pre-drawn, never rotated or stretched. */
    private static final int SCALE = 1;
    /** Barely visible on purpose: the ring only hints at the path of the arrows, which are what the player looks at. */
    private static final float RING_ALPHA = 0.10F;
    /** Ticks the arrow pulses (pushed out PULSE_PUSH px and back in) when its enemy sees the player. */
    private static final int PULSE_TICKS = 8;

    private static final int ARROW_SIZE = 20;
    private static final float LEVEL_EASE = 0.35F;
    private static final float ALPHA_EASE = 0.30F;
    private static final int PULSE_PUSH = 4;

    private static final Int2ObjectOpenHashMap<Marker> MARKERS = new Int2ObjectOpenHashMap<>();

    private SuspicionHud() {}

    private static final class Marker {
        float level;
        float levelPrev;
        float alpha;
        float alphaPrev;
        boolean engaged;
        int pulse;
        boolean wanted;
        /** The enemy sees the player: the arrow follows it. */
        boolean seen;
        /** Where the arrow points while it is not seen: the enemy's position when it last saw the player. */
        Vec3 anchor;
    }

    /** A ring sprite: side of the square texture and radius of the middle of its line, where the arrows sit (px). */
    private record Ring(ResourceLocation texture, int size, int radius) {}

    private record Candidate(Mob mob, boolean engaged, float level, double distance) {}

    private static ResourceLocation[][] loadArrows() {
        String[] states = {"", "_alerta1", "_alerta2", "_alerta3", "_alerta4", "_spotted"};
        ResourceLocation[][] sprites = new ResourceLocation[states.length][DIRECTIONS];
        for (int state = 0; state < states.length; state++) {
            for (int dir = 0; dir < DIRECTIONS; dir++) {
                sprites[state][dir] = texture(String.format("stealth_arrow%s_dir%02d", states[state], dir));
            }
        }
        return sprites;
    }

    private static Ring ringFor(int guiHeight) {
        float wanted = RADIUS * guiHeight;
        Ring best = RINGS[0];
        for (Ring ring : RINGS) {
            if (Math.abs(ring.radius() * SCALE - wanted) < Math.abs(best.radius() * SCALE - wanted)) {
                best = ring;
            }
        }
        return best;
    }

    private static ResourceLocation texture(String name) {
        return ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "textures/gui/" + name + ".png");
    }

    static void register(RegisterGuiLayersEvent event) {
        event.registerAbove(VanillaGuiLayers.CROSSHAIR, LAYER, SuspicionHud::render);
    }

    static void reset() {
        MARKERS.clear();
    }

    // --- tick: who gets an arrow, and how it eases ---

    static void onClientTick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null || mc.level == null) {
            reset();
            return;
        }
        if (mc.isPaused()) {
            return;
        }
        boolean show = player.isAlive() && !player.isSpectator() && !player.isCreative() && StealthMode.isSneaking(player);
        List<Candidate> chosen = show ? candidates(mc, player) : List.of();

        for (Marker marker : MARKERS.values()) {
            marker.wanted = false;
        }
        for (Candidate candidate : chosen) {
            int id = candidate.mob().getId();
            Marker marker = MARKERS.get(id);
            if (marker == null) {
                // No sign of sight yet (a hit, a chase begun in vanilla): no arrow unless the player can see the mob,
                // or its first position would give away where it stands behind a wall.
                if (!ClientPayloadHandler.seen(id) && !player.hasLineOfSight(candidate.mob())) {
                    continue;
                }
                marker = new Marker();
                marker.level = candidate.level();
                marker.levelPrev = marker.level;
                marker.engaged = candidate.engaged();
                // Seen by the server, or seen by the player just now: pointing at where it stands is no leak.
                marker.anchor = candidate.mob().position();
                MARKERS.put(id, marker);
            }
            marker.seen = ClientPayloadHandler.seen(id);
            marker.wanted = true;
            marker.levelPrev = marker.level;
            marker.level += (candidate.level() - marker.level) * LEVEL_EASE;
            if (candidate.engaged() && !marker.engaged) {
                marker.pulse = PULSE_TICKS;
            }
            marker.engaged = candidate.engaged();
            marker.alphaPrev = marker.alpha;
            marker.alpha += (1F - marker.alpha) * ALPHA_EASE;
        }

        // Not wanted any more: colour and level stay while the arrow fades out.
        IntOpenHashSet gone = new IntOpenHashSet();
        for (var entry : MARKERS.int2ObjectEntrySet()) {
            Marker marker = entry.getValue();
            if (!marker.wanted) {
                marker.alphaPrev = marker.alpha;
                marker.alpha += (0F - marker.alpha) * ALPHA_EASE;
                marker.levelPrev = marker.level;
            }
            if (marker.pulse > 0) {
                marker.pulse--;
            }
            if (marker.alpha < 0.02F && !marker.wanted || mc.level.getEntity(entry.getIntKey()) == null) {
                gone.add(entry.getIntKey());
            }
        }
        gone.forEach(id -> MARKERS.remove(id));
    }

    /** Only mobs the server reports a suspicion level for, so never one that has not noticed the player. */
    private static List<Candidate> candidates(Minecraft mc, LocalPlayer player) {
        var suspicion = ClientPayloadHandler.suspicion();
        List<Candidate> found = new ArrayList<>();
        for (int id : suspicion.keySet()) {
            if (mc.level.getEntity(id) instanceof Mob mob && mob.isAlive()) {
                found.add(candidate(mob, suspicion.get(id), mob.distanceTo(player)));
            }
        }
        found.sort(Comparator.comparing(Candidate::engaged).reversed()
                .thenComparing(Comparator.comparingDouble(Candidate::level).reversed())
                .thenComparingDouble(Candidate::distance));
        return found.size() > MAX_MARKERS ? found.subList(0, MAX_MARKERS) : found;
    }

    private static Candidate candidate(Mob mob, float level, double distance) {
        return new Candidate(mob, ClientPayloadHandler.engaged(mob.getId()), level, distance);
    }

    // --- render ---

    private static void render(GuiGraphics graphics, DeltaTracker delta) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null || mc.level == null || mc.options.hideGui || MARKERS.isEmpty()) {
            return;
        }
        float partial = delta.getGameTimeDeltaPartialTick(true);
        float cameraYaw = mc.gameRenderer.getMainCamera().getYRot();
        Vec3 eye = player.getEyePosition(partial);
        int cx = graphics.guiWidth() / 2;
        int cy = graphics.guiHeight() / 2;
        Ring ring = ringFor(graphics.guiHeight());
        int radius = ring.radius() * SCALE;

        record Drawn(Marker marker, float angle) {}
        List<Drawn> drawn = new ArrayList<>();
        float maxAlpha = 0F;
        for (var entry : MARKERS.int2ObjectEntrySet()) {
            Entity mob = mc.level.getEntity(entry.getIntKey());
            if (mob == null) {
                continue;
            }
            Marker marker = entry.getValue();
            if (marker.seen || marker.anchor == null) {
                marker.anchor = mob.getPosition(partial);
            }
            Vec3 to = marker.anchor.subtract(eye);
            float bearing = (float) (Mth.atan2(to.z, to.x) * Mth.RAD_TO_DEG) - 90F;
            drawn.add(new Drawn(marker, Mth.wrapDegrees(bearing - cameraYaw)));
            maxAlpha = Math.max(maxAlpha, Mth.lerp(partial, marker.alphaPrev, marker.alpha));
        }
        if (drawn.isEmpty()) {
            return;
        }
        // The most dangerous last, so red is on top.
        drawn.sort(Comparator.comparing((Drawn d) -> d.marker().engaged).thenComparingDouble(d -> d.marker().level));

        RenderSystem.enableBlend();
        RenderSystem.defaultBlendFunc();
        graphics.setColor(1F, 1F, 1F, RING_ALPHA * maxAlpha);
        int size = ring.size();
        graphics.pose().pushPose();
        graphics.pose().translate(cx, cy, 0);
        graphics.pose().scale(SCALE, SCALE, 1F);
        graphics.blit(ring.texture(), -size / 2, -size / 2, 0, 0, size, size, size, size);
        graphics.pose().popPose();

        for (Drawn d : drawn) {
            Marker marker = d.marker();
            float alpha = Mth.lerp(partial, marker.alphaPrev, marker.alpha);
            float level = Mth.lerp(partial, marker.levelPrev, marker.level);
            int push = marker.pulse > 0 ? Math.round(PULSE_PUSH * Math.min(1F, (marker.pulse - partial) / PULSE_TICKS)) : 0;
            // The sprite is pre-drawn for this direction (nearest of 16), so it is only moved, never rotated.
            float rad = d.angle() * Mth.DEG_TO_RAD;
            int x = Math.round(cx + Mth.sin(rad) * (radius + push));
            int y = Math.round(cy - Mth.cos(rad) * (radius + push));
            int direction = Math.floorMod(Math.round(d.angle() / (360F / DIRECTIONS)), DIRECTIONS);
            int state = SPOTTED_STATE;
            if (!marker.engaged) {
                // The yellow fills the grey arrow from its base to its tip, in FILL_STEPS steps.
                state = level > 0.02F ? Math.max(1, Math.round(Mth.clamp(level, 0F, 1F) * FILL_STEPS)) : 0;
            }
            graphics.pose().pushPose();
            graphics.pose().translate(x, y, 0);
            graphics.pose().scale(SCALE, SCALE, 1F);
            graphics.setColor(1F, 1F, 1F, Mth.clamp(alpha, 0F, 1F));
            graphics.blit(ARROWS[state][direction], -ARROW_SIZE / 2, -ARROW_SIZE / 2, 0, 0, ARROW_SIZE, ARROW_SIZE,
                    ARROW_SIZE, ARROW_SIZE);
            graphics.pose().popPose();
        }
        graphics.setColor(1F, 1F, 1F, 1F);
        RenderSystem.disableBlend();
    }
}
