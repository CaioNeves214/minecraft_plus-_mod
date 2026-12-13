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
 * While in stealth (Shift held, or in cover), a ring around the crosshair with one arrow per nearby enemy, pointing the
 * way the enemy is: white when it is near and has not noticed the player, yellow filling up while it grows suspicious,
 * red once it has seen the player. Purely visual: nothing is sent to the server, the levels come from the
 * {@code SuspicionSyncPayload} the server already sends.
 *
 * <p>First version, to be tuned: every number the player may want changed is a constant below.
 */
public final class SuspicionHud {
    private static final ResourceLocation LAYER = ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "suspicion_hud");
    private static final ResourceLocation RING = texture("stealth_ring");
    private static final ResourceLocation CALM = texture("stealth_arrow_calm");
    private static final ResourceLocation ALERT = texture("stealth_arrow_alert");
    private static final ResourceLocation SPOTTED = texture("stealth_arrow_spotted");

    /** Enemies this close (blocks) get an arrow even when they have noticed nothing. */
    private static final double RANGE = 24;
    /** ... as long as they are within this many blocks above or below the player. */
    private static final double MAX_HEIGHT_DIFF = 8;
    private static final int MAX_MARKERS = 8;
    /** Radius of the ring, as a fraction of the GUI height. */
    private static final float RADIUS = 0.22F;
    /** The arrow sprites are 32 px; this scales them on screen (0.5 = 16 px). */
    private static final float ARROW_SCALE = 0.5F;
    private static final float RING_ALPHA = 0.25F;
    /** Ticks the arrow pulses (grows from 1.35 back to 1) when its enemy sees the player. */
    private static final int PULSE_TICKS = 8;

    private static final int ARROW_SIZE = 32;
    private static final int RING_TEXTURE_SIZE = 128;
    /** Last opaque row of the arrow sprite (the alert fill grows up from it; the tip is at row 2). */
    private static final int FILL_BOTTOM = 28;
    private static final float LEVEL_EASE = 0.35F;
    private static final float ALPHA_EASE = 0.30F;
    private static final float NEAR_ALPHA = 0.9F;
    private static final float FAR_ALPHA = 0.35F;
    private static final double NEAR_DISTANCE = 8;
    private static final float PULSE_SIZE = 0.35F;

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
    }

    private record Candidate(Mob mob, boolean engaged, float level, double distance) {}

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
                marker = new Marker();
                marker.level = candidate.level();
                marker.levelPrev = marker.level;
                marker.engaged = candidate.engaged();
                MARKERS.put(id, marker);
            }
            marker.wanted = true;
            marker.levelPrev = marker.level;
            marker.level += (candidate.level() - marker.level) * LEVEL_EASE;
            if (candidate.engaged() && !marker.engaged) {
                marker.pulse = PULSE_TICKS;
            }
            marker.engaged = candidate.engaged();
            float target = candidate.level() > 0 || candidate.engaged() ? 1F
                    : (float) Mth.clampedLerp(NEAR_ALPHA, FAR_ALPHA,
                            (candidate.distance() - NEAR_DISTANCE) / (RANGE - NEAR_DISTANCE));
            marker.alphaPrev = marker.alpha;
            marker.alpha += (target - marker.alpha) * ALPHA_EASE;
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

    private static List<Candidate> candidates(Minecraft mc, LocalPlayer player) {
        var suspicion = ClientPayloadHandler.suspicion();
        List<Candidate> found = new ArrayList<>();
        IntOpenHashSet seen = new IntOpenHashSet();
        for (Mob mob : mc.level.getEntitiesOfClass(Mob.class, player.getBoundingBox().inflate(RANGE, MAX_HEIGHT_DIFF, RANGE),
                mob -> mob.isAlive() && mob.getType().is(VisionSensor.PERCEPTIVE) && !mob.isNoAi()
                        && !mob.isInvisibleTo(player))) {
            double distance = mob.distanceTo(player);
            if (distance <= RANGE && Math.abs(mob.getY() - player.getY()) <= MAX_HEIGHT_DIFF) {
                seen.add(mob.getId());
                found.add(candidate(mob, suspicion.get(mob.getId()), distance));
            }
        }
        // Whoever has a suspicion level is shown at any distance.
        for (int id : suspicion.keySet()) {
            Entity entity = mc.level.getEntity(id);
            if (entity instanceof Mob mob && mob.isAlive() && !seen.contains(id)) {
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
        float cx = graphics.guiWidth() / 2F;
        float cy = graphics.guiHeight() / 2F;
        float radius = RADIUS * graphics.guiHeight();

        record Drawn(Marker marker, float angle) {}
        List<Drawn> drawn = new ArrayList<>();
        float maxAlpha = 0F;
        for (var entry : MARKERS.int2ObjectEntrySet()) {
            Entity mob = mc.level.getEntity(entry.getIntKey());
            if (mob == null) {
                continue;
            }
            Marker marker = entry.getValue();
            Vec3 to = mob.getPosition(partial).subtract(eye);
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
        int diameter = Math.round(2 * radius);
        graphics.setColor(1F, 1F, 1F, RING_ALPHA * maxAlpha);
        graphics.blit(RING, Math.round(cx - radius), Math.round(cy - radius), diameter, diameter, 0F, 0F,
                RING_TEXTURE_SIZE, RING_TEXTURE_SIZE, RING_TEXTURE_SIZE, RING_TEXTURE_SIZE);

        for (Drawn d : drawn) {
            Marker marker = d.marker();
            float alpha = Mth.lerp(partial, marker.alphaPrev, marker.alpha);
            float level = Mth.lerp(partial, marker.levelPrev, marker.level);
            float pulse = marker.pulse > 0 ? 1F + PULSE_SIZE * Math.min(1F, (marker.pulse - partial) / PULSE_TICKS) : 1F;
            graphics.pose().pushPose();
            graphics.pose().translate(cx, cy, 0);
            graphics.pose().mulPose(Axis.ZP.rotationDegrees(d.angle()));
            graphics.pose().translate(0, -radius, 0);
            graphics.pose().scale(ARROW_SCALE * pulse, ARROW_SCALE * pulse, 1F);
            graphics.setColor(1F, 1F, 1F, Mth.clamp(alpha, 0F, 1F));
            if (marker.engaged) {
                blitArrow(graphics, SPOTTED);
            } else {
                blitArrow(graphics, CALM);
                if (level > 0.02F) {
                    // The yellow fills the white arrow from its base to its tip.
                    int rows = Math.round(Mth.lerp(Mth.clamp(level, 0F, 1F), 6F, FILL_BOTTOM - 1F));
                    int top = FILL_BOTTOM + 1 - rows;
                    graphics.blit(ALERT, -ARROW_SIZE / 2, top - ARROW_SIZE / 2, ARROW_SIZE, rows, 0F, top, ARROW_SIZE, rows,
                            ARROW_SIZE, ARROW_SIZE);
                }
            }
            graphics.pose().popPose();
        }
        graphics.setColor(1F, 1F, 1F, 1F);
        RenderSystem.disableBlend();
    }

    private static void blitArrow(GuiGraphics graphics, ResourceLocation sprite) {
        graphics.blit(sprite, -ARROW_SIZE / 2, -ARROW_SIZE / 2, 0, 0, ARROW_SIZE, ARROW_SIZE, ARROW_SIZE, ARROW_SIZE);
    }
}
