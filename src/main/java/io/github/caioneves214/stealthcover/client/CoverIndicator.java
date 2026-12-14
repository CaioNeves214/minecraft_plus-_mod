package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverScanner;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterGuiLayersEvent;
import net.neoforged.neoforge.client.event.RenderLevelStageEvent;

import javax.annotation.Nullable;

/**
 * While Shift is held outside cover, marks the cover V would take: one white outline that follows the wall's blocks and,
 * just above it, a keycap with "Cover". The wall comes from {@link CoverScanner#findNearest}, the same call the server
 * makes when V is pressed, so the marker is what the key will actually do.
 *
 * <p>While already in cover (no Shift needed) it marks the other cover V would run to instead, from
 * {@link CoverScanner#findDash}, the same call the server makes for that V.
 *
 * <p>Purely visual and client-only. The scan is a handful of block reads every few ticks, only while Shift is held.
 * The keycap lives in the world (it is projected from a point above the wall), not fixed on the HUD.
 */
public final class CoverIndicator {
    private static final ResourceLocation LAYER = ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "cover_indicator");
    private static final ResourceLocation KEY_V = texture("key_v");
    private static final ResourceLocation KEY_BLANK = texture("key_blank");
    /** Ticks between scans while the key is held. */
    private static final int SCAN_TICKS = 3;
    /** How many blocks high the wall is read from the player's feet (a wall is at most this tall as cover). */
    private static final int WALL_HEIGHT = 2;
    /** The keycap texture is drawn natively at this size, in texels. */
    private static final int KEY_SIZE = 12;
    /** Whole-number scale of the keycap pixel art (a fractional scale would blur the texels). */
    private static final int SCALE = 1;
    /** The label and the key name are text, not pixel art: they are drawn at this fraction of the font's size. */
    private static final float TEXT_SCALE = 0.75F;
    /** GUI pixels between the keycap and the label. */
    private static final int GAP = 2;
    /** The keycap floats this far above the top of the outline, blocks. */
    private static final double LABEL_LIFT = 0.2;
    /** Keeps the label this many GUI pixels inside the screen edges. */
    private static final int MARGIN = 4;

    /** The cover V would take, and its blocks merged into one shape (world coordinates). */
    @Nullable
    private static CoverScanner.Spot target;
    @Nullable
    private static VoxelShape wall;
    private static int cooldown;

    private CoverIndicator() {}

    private static ResourceLocation texture(String name) {
        return ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "textures/gui/" + name + ".png");
    }

    static void register(RegisterGuiLayersEvent event) {
        event.registerAboveAll(LAYER, CoverIndicator::renderLabel);
    }

    static void reset() {
        target = null;
        wall = null;
        cooldown = 0;
    }

    static void onClientTick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null || mc.level == null || mc.screen != null || !player.isAlive() || player.isSpectator()
                || !player.onGround()) {
            reset();
            return;
        }
        // Outside cover the indicator needs Shift (taking cover does); in cover the player is already crouched, so it
        // shows the other cover V would run to, without Shift.
        CoverState state = ModAttachments.stateOf(player);
        boolean switching = state == CoverState.IN_COVER;
        if (!switching && (state != CoverState.NONE || !player.isShiftKeyDown())) {
            reset();
            return;
        }
        if (cooldown-- > 0) {
            return;
        }
        cooldown = SCAN_TICKS;
        if (switching) {
            PlayerCoverData data = ModAttachments.cover(player);
            CoverTrack track = data.track();
            Direction normal = data.wallNormal();
            CoverScanner.Dash dash = track == null || normal == null ? null
                    : CoverScanner.findDash(mc.level, player.position(), player.getYRot(), track, normal);
            target = dash == null ? null : dash.spot();
        } else {
            target = CoverScanner.findNearest(mc.level, player.position(), player.getYRot());
        }
        wall = target == null ? null : wallShape(mc.level, target);
    }

    /**
     * The blocks of the wall the cover runs along (the track's own extent, which is also how far the player can
     * strafe), merged from their collision shapes. The outline drawn from it follows steps and partial blocks, with no
     * line between neighbours and none around empty space.
     */
    @Nullable
    private static VoxelShape wallShape(Level level, CoverScanner.Spot spot) {
        CoverTrack track = spot.track();
        double step = spot.normal().getAxisDirection().getStep();
        // The stand line sits 0.31 in front of the face; the wall's blocks are on the other side of the face.
        int across = Mth.floor(track.line() - step * 0.31 - step * 0.5);
        int from = Mth.floor(track.min() - 0.3 + 1.0E-4);
        int to = Mth.floor(track.max() + 0.3 - 1.0E-4);
        int y0 = Mth.floor(track.y() + 1.0E-4);
        VoxelShape wall = Shapes.empty();
        for (int along = from; along <= to; along++) {
            for (int dy = 0; dy < WALL_HEIGHT; dy++) {
                BlockPos pos = track.alongX() ? new BlockPos(along, y0 + dy, across) : new BlockPos(across, y0 + dy, along);
                VoxelShape shape = level.getBlockState(pos).getCollisionShape(level, pos);
                if (shape.isEmpty()) {
                    break;
                }
                wall = Shapes.or(wall, shape.move(pos.getX(), pos.getY(), pos.getZ()));
            }
        }
        return wall.isEmpty() ? null : wall;
    }

    // --- outline around the whole cover ---

    static void onRenderLevel(RenderLevelStageEvent event) {
        VoxelShape shape = wall;
        Minecraft mc = Minecraft.getInstance();
        if (shape == null || event.getStage() != RenderLevelStageEvent.Stage.AFTER_TRANSLUCENT_BLOCKS) {
            return;
        }
        Vec3 camera = event.getCamera().getPosition();
        MultiBufferSource.BufferSource buffers = mc.renderBuffers().bufferSource();
        VertexConsumer lines = buffers.getBuffer(RenderType.lines());
        outline(event.getPoseStack().last(), lines, shape, -camera.x, -camera.y, -camera.z);
        buffers.endBatch(RenderType.lines());
    }

    /** White edges of a shape, like the vanilla block outline (the vanilla helper is private). */
    private static void outline(PoseStack.Pose pose, VertexConsumer lines, VoxelShape shape, double ox, double oy,
                                double oz) {
        shape.forAllEdges((x1, y1, z1, x2, y2, z2) -> {
            float dx = (float) (x2 - x1);
            float dy = (float) (y2 - y1);
            float dz = (float) (z2 - z1);
            float length = Mth.sqrt(dx * dx + dy * dy + dz * dz);
            dx /= length;
            dy /= length;
            dz /= length;
            lines.addVertex(pose, (float) (x1 + ox), (float) (y1 + oy), (float) (z1 + oz))
                    .setColor(1F, 1F, 1F, 1F).setNormal(pose, dx, dy, dz);
            lines.addVertex(pose, (float) (x2 + ox), (float) (y2 + oy), (float) (z2 + oz))
                    .setColor(1F, 1F, 1F, 1F).setNormal(pose, dx, dy, dz);
        });
    }

    // --- keycap and label above the outline ---

    private static void renderLabel(GuiGraphics graphics, DeltaTracker delta) {
        Minecraft mc = Minecraft.getInstance();
        CoverScanner.Spot spot = target;
        VoxelShape shape = wall;
        LocalPlayer player = mc.player;
        if (spot == null || shape == null || player == null || mc.options.hideGui) {
            return;
        }
        double[] screen = AimReticle.project(mc, labelAnchor(player, spot, shape, delta), graphics.guiWidth(),
                graphics.guiHeight());
        if (screen == null) {
            return;
        }
        Font font = mc.font;
        Component label = Component.translatable("hud.stealthcover.cover");
        int keyPx = KEY_SIZE * SCALE;
        int width = Math.round(keyPx + GAP + font.width(label) * TEXT_SCALE);
        int height = keyPx;
        // Bottom centre of the group on the anchor, kept inside the screen.
        int x = Mth.clamp((int) Math.round(screen[0]) - width / 2, MARGIN, graphics.guiWidth() - MARGIN - width);
        int y = Mth.clamp((int) Math.round(screen[1]) - height, MARGIN, graphics.guiHeight() - MARGIN - height);

        graphics.pose().pushPose();
        graphics.pose().translate(x, y, 0);
        // The pixel art is the V key; if the player rebound the cover key, a blank cap carries the key's name.
        graphics.pose().pushPose();
        graphics.pose().scale(SCALE, SCALE, 1F);
        boolean isV = CoverKeyMappings.COVER.getKey().getValue() == InputConstants.KEY_V;
        graphics.blit(isV ? KEY_V : KEY_BLANK, 0, 0, 0, 0, KEY_SIZE, KEY_SIZE, KEY_SIZE, KEY_SIZE);
        graphics.pose().popPose();
        // Text rows sit 3 GUI pixels below the top of the keycap (as they did when everything was drawn at 0.75).
        if (!isV) {
            Component name = CoverKeyMappings.COVER.getTranslatedKeyMessage();
            drawText(graphics, font, name, (keyPx - font.width(name) * TEXT_SCALE) / 2F, 0x555555, false);
        }
        drawText(graphics, font, label, keyPx + GAP, 0xFFFFFF, true);
        graphics.pose().popPose();
    }

    private static void drawText(GuiGraphics graphics, Font font, Component text, float x, int color, boolean shadow) {
        graphics.pose().pushPose();
        graphics.pose().translate(x, 3F, 0F);
        graphics.pose().scale(TEXT_SCALE, TEXT_SCALE, 1F);
        graphics.drawString(font, text, 0, 0, color, shadow);
        graphics.pose().popPose();
    }

    /**
     * The point just above the wall's top where the keycap hangs: on the wall face, at the spot the player's view
     * ray crosses it (or the player's own position along the wall when the ray doesn't), kept within the wall.
     */
    private static Vec3 labelAnchor(LocalPlayer player, CoverScanner.Spot spot, VoxelShape wall, DeltaTracker delta) {
        AABB box = wall.bounds();
        CoverTrack track = spot.track();
        float partialTick = delta.getGameTimeDeltaPartialTick(true);
        Vec3 eye = player.getEyePosition(partialTick);
        Vec3 look = player.getViewVector(partialTick);
        Direction normal = spot.normal();
        // The face the player stands in front of: the wall side the normal points to.
        double face = switch (normal) {
            case SOUTH -> box.maxZ;
            case NORTH -> box.minZ;
            case EAST -> box.maxX;
            default -> box.minX;
        };
        double lookAcross = track.across(look);
        double along = track.along(eye);
        double t = lookAcross == 0 ? -1 : (face - track.across(eye)) / lookAcross;
        if (t > 0) {
            along = track.along(eye) + t * track.along(look);
        }
        double lo = track.alongX() ? box.minX : box.minZ;
        double hi = track.alongX() ? box.maxX : box.maxZ;
        along = Mth.clamp(along, lo + 0.3, Math.max(lo + 0.3, hi - 0.3));
        // The top of the wall right there, which on a stepped wall is not the top of the whole wall. VoxelShape#max
        // takes the other two axes in cycle order, so z then x; it is -infinity where a partial shape has a hole.
        Vec3 inside = track.vec(along, 0, face - normal.getAxisDirection().getStep() * 0.05);
        double top = wall.max(Direction.Axis.Y, inside.z, inside.x);
        return track.vec(along, (Double.isInfinite(top) ? box.maxY : top) + LABEL_LIFT, face);
    }
}
