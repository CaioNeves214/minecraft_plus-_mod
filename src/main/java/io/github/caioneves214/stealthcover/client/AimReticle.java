package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.platform.GlStateManager;
import com.mojang.blaze3d.systems.RenderSystem;
import net.minecraft.client.Camera;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.RegisterGuiLayersEvent;
import net.neoforged.neoforge.client.event.ViewportEvent;
import org.joml.Vector3f;

import io.github.caioneves214.stealthcover.StealthCover;

import javax.annotation.Nullable;

/**
 * Crosshair for the over-the-shoulder camera. Vanilla draws none in third person, and here the camera sits
 * beside the player, so the screen centre is not where the arrow goes. This marks the point the player's own
 * aim ray (eye, along the view direction) reaches, projected through the camera onto the screen.
 *
 * <p>Purely visual and client-only: a block ray and an entity ray per frame, nothing sent.
 */
public final class AimReticle {
    private static final ResourceLocation LAYER = ResourceLocation.fromNamespaceAndPath(StealthCover.MODID, "aim_reticle");
    private static final ResourceLocation CROSSHAIR = ResourceLocation.withDefaultNamespace("hud/crosshair");
    /** How far the aim ray looks for something to hit, blocks. Past it (or in the sky) the point stays on the ray. */
    private static final double RANGE = 128.0;

    /** Vertical field of view of the last world render, degrees (includes sprint and bow zoom). */
    private static double fov = 70.0;

    private AimReticle() {}

    static void register(RegisterGuiLayersEvent event) {
        event.registerAboveAll(LAYER, AimReticle::render);
    }

    static void onFov(ViewportEvent.ComputeFov event) {
        if (event.usedConfiguredFov()) {
            fov = event.getFOV();
        }
    }

    private static void render(GuiGraphics graphics, DeltaTracker delta) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null || !ShoulderCamera.active() || !player.isAlive() || mc.options.hideGui) {
            return;
        }
        float partialTick = delta.getGameTimeDeltaPartialTick(true);
        Vec3 eye = player.getEyePosition(partialTick);
        Vec3 look = player.getViewVector(partialTick);
        Vec3 point = aimPoint(player, eye, look);

        double[] screen = project(mc, point, graphics.guiWidth(), graphics.guiHeight());
        if (screen == null) {
            return;
        }
        double x = screen[0];
        double y = screen[1];

        RenderSystem.enableBlend();
        RenderSystem.blendFuncSeparate(GlStateManager.SourceFactor.ONE_MINUS_DST_COLOR,
                GlStateManager.DestFactor.ONE_MINUS_SRC_COLOR, GlStateManager.SourceFactor.ONE,
                GlStateManager.DestFactor.ZERO);
        graphics.blitSprite(CROSSHAIR, (int) Math.round(x) - 7, (int) Math.round(y) - 7, 15, 15);
        RenderSystem.defaultBlendFunc();
        RenderSystem.disableBlend();
    }

    /**
     * Where a world point lands on the GUI, in GUI pixels, through the camera the player sees with (look/left/up
     * vectors and the last field of view), or null when it is behind the camera.
     */
    @Nullable
    static double[] project(Minecraft mc, Vec3 point, double width, double height) {
        Camera camera = mc.gameRenderer.getMainCamera();
        Vec3 toPoint = point.subtract(camera.getPosition());
        Vector3f forward = camera.getLookVector();
        Vector3f left = camera.getLeftVector();
        Vector3f up = camera.getUpVector();
        double depth = toPoint.x * forward.x() + toPoint.y * forward.y() + toPoint.z * forward.z();
        if (depth < 0.05) {
            return null;
        }
        double tan = Math.tan(Math.toRadians(fov) / 2.0);
        double sideways = toPoint.x * left.x() + toPoint.y * left.y() + toPoint.z * left.z();
        double upwards = toPoint.x * up.x() + toPoint.y * up.y() + toPoint.z * up.z();
        return new double[] {
                width / 2.0 - sideways / depth / (tan * width / height) * width / 2.0,
                height / 2.0 - upwards / depth / tan * height / 2.0};
    }

    /** First block or entity on the aim ray, or the far end of the ray when nothing is in the way. */
    private static Vec3 aimPoint(LocalPlayer player, Vec3 eye, Vec3 look) {
        Vec3 end = eye.add(look.scale(RANGE));
        HitResult blocks = player.level().clip(
                new ClipContext(eye, end, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, player));
        Vec3 nearest = blocks.getType() == HitResult.Type.MISS ? end : blocks.getLocation();
        double limit = nearest.distanceToSqr(eye);
        AABB box = player.getBoundingBox().expandTowards(look.scale(RANGE)).inflate(1.0);
        EntityHitResult entity = ProjectileUtil.getEntityHitResult(player, eye, nearest, box,
                AimReticle::targetable, limit);
        return entity != null ? entity.getLocation() : nearest;
    }

    private static boolean targetable(Entity entity) {
        return !entity.isSpectator() && entity.isPickable();
    }
}
