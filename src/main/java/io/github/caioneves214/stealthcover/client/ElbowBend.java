package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import com.zigythebird.playeranim.api.PlayerAnimationAccess;
import com.zigythebird.playeranimcore.animation.layered.IAnimation;
import com.zigythebird.playeranimcore.bones.PlayerAnimBone;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.player.AbstractClientPlayer;
import org.joml.Vector3f;

/**
 * Elbows for the player model. Player Animation Library reads a {@code bend} for each limb from the animations, but draws
 * nothing with it on this version of the game: here the arm's box is cut at the elbow and its lower half turned, with the
 * cut on the plane halfway between the two, so the skin stays closed. The sleeve and the chestplate copy the arm's pose
 * ({@code ModelPart#copyFrom}) and so its bend; the item in the hand follows through {@link #toHand}. Render-only.
 */
public final class ElbowBend {
    /** Holds the bend of a part, in radians: negative brings the forearm forward, like the part's own X rotation. */
    public interface Part {
        float stealthcover$bend();

        void stealthcover$setBend(float bend);
    }

    /** From the shoulder's pivot to the elbow, in blocks: the middle of the arm, as in the Blockbench model. */
    private static final float ELBOW = 4 / 16F;
    private static final float MIN_BEND = 0.01F;
    /** Past this the inner edge of the cut would run through the shoulder. */
    private static final float MAX_BEND = 2.1F;

    private ElbowBend() {}

    /** Gives the arms the bend of the cover animation playing on {@code player}; straight without one. */
    public static void apply(PlayerModel<?> model, AbstractClientPlayer player) {
        Minecraft mc = Minecraft.getInstance();
        // In first person the arms are drawn straight, by themselves, with this same model.
        boolean firstPerson = player == mc.getCameraEntity() && mc.options.getCameraType().isFirstPerson();
        IAnimation layer = firstPerson ? null : PlayerAnimationAccess.getPlayerAnimationLayer(player, CoverAnimations.LAYER);
        bend(layer, "right_arm", model.rightArm, model.rightSleeve);
        bend(layer, "left_arm", model.leftArm, model.leftSleeve);
    }

    private static void bend(IAnimation layer, String bone, ModelPart arm, ModelPart sleeve) {
        float bend = 0;
        if (layer != null && layer.isActive()) {
            bend = Math.clamp(layer.get3DTransform(new PlayerAnimBone(bone)).getBend(), -MAX_BEND, MAX_BEND);
        }
        ((Part) (Object) arm).stealthcover$setBend(bend);
        ((Part) (Object) sleeve).stealthcover$setBend(bend);
    }

    public static boolean isBent(float bend) {
        return Math.abs(bend) > MIN_BEND;
    }

    /** Moves from the straight arm's space to that of its forearm, where the hand is. */
    public static void toHand(ModelPart arm, PoseStack poseStack) {
        float bend = ((Part) (Object) arm).stealthcover$bend();
        if (isBent(bend)) {
            poseStack.translate(0, ELBOW, 0);
            poseStack.mulPose(Axis.XP.rotation(bend));
            poseStack.translate(0, -ELBOW, 0);
        }
    }

    /** Draws the boxes of an arm bent at the elbow, in place of {@code ModelPart#compile}. */
    public static void draw(List<ModelPart.Cube> cubes, float bend, PoseStack.Pose pose, VertexConsumer out, int light, int overlay, int color) {
        Quads quads = new Quads();
        PoseStack.Pose local = new PoseStack().last();
        for (ModelPart.Cube cube : cubes) {
            cube.compile(local, quads, light, overlay, color);
        }
        List<Vertex> all = quads.vertices;
        for (int i = 0; i + 3 < all.size(); i += 4) {
            List<Vertex> quad = all.subList(i, i + 4);
            emit(half(quad, true), false, bend, pose, out, light, overlay, color);
            emit(half(quad, false), true, bend, pose, out, light, overlay, color);
        }
    }

    private record Vertex(float x, float y, float z, float u, float v, float nx, float ny, float nz) {
        /** The point of the edge to {@code to} that is level with the elbow. */
        Vertex atElbow(Vertex to) {
            float t = (ELBOW - y) / (to.y - y);
            return new Vertex(x + (to.x - x) * t, ELBOW, z + (to.z - z) * t, u + (to.u - u) * t, v + (to.v - v) * t, nx, ny, nz);
        }
    }

    /** The part of a face above the elbow (towards the shoulder) or below it. */
    private static List<Vertex> half(List<Vertex> quad, boolean upper) {
        List<Vertex> kept = new ArrayList<>(4);
        for (int i = 0; i < 4; i++) {
            Vertex a = quad.get(i);
            Vertex b = quad.get((i + 1) % 4);
            boolean aIn = upper ? a.y < ELBOW : a.y > ELBOW;
            boolean bIn = upper ? b.y < ELBOW : b.y > ELBOW;
            if (aIn) {
                kept.add(a);
            }
            if (aIn != bIn) {
                kept.add(a.atElbow(b));
            }
        }
        return kept;
    }

    private static void emit(List<Vertex> face, boolean forearm, float bend, PoseStack.Pose pose, VertexConsumer out, int light, int overlay,
                             int color) {
        if (face.size() != 4) {
            return; // the faces run along the arm or across it: the cut leaves four corners or none
        }
        float sin = (float) Math.sin(bend);
        float cos = (float) Math.cos(bend);
        float slope = -(float) Math.tan(bend / 2);
        Vector3f point = new Vector3f();
        Vector3f normal = new Vector3f();
        for (Vertex vertex : face) {
            if (vertex.y == ELBOW) {
                point.set(vertex.x, ELBOW + slope * vertex.z, vertex.z); // on the plane both halves share
            } else if (forearm) {
                float down = vertex.y - ELBOW;
                point.set(vertex.x, ELBOW + down * cos - vertex.z * sin, down * sin + vertex.z * cos);
            } else {
                point.set(vertex.x, vertex.y, vertex.z);
            }
            if (forearm) {
                normal.set(vertex.nx, vertex.ny * cos - vertex.nz * sin, vertex.ny * sin + vertex.nz * cos);
            } else {
                normal.set(vertex.nx, vertex.ny, vertex.nz);
            }
            pose.pose().transformPosition(point);
            pose.transformNormal(normal.x, normal.y, normal.z, normal);
            out.addVertex(point.x, point.y, point.z, color, vertex.u, vertex.v, overlay, light, normal.x, normal.y, normal.z);
        }
    }

    /** Collects the faces of a box as the game would draw them. */
    private static final class Quads implements VertexConsumer {
        private final List<Vertex> vertices = new ArrayList<>(24);

        @Override
        public void addVertex(float x, float y, float z, int color, float u, float v, int overlay, int light, float nx, float ny, float nz) {
            vertices.add(new Vertex(x, y, z, u, v, nx, ny, nz));
        }

        @Override
        public VertexConsumer addVertex(float x, float y, float z) {
            return this;
        }

        @Override
        public VertexConsumer setColor(int red, int green, int blue, int alpha) {
            return this;
        }

        @Override
        public VertexConsumer setUv(float u, float v) {
            return this;
        }

        @Override
        public VertexConsumer setUv1(int u, int v) {
            return this;
        }

        @Override
        public VertexConsumer setUv2(int u, int v) {
            return this;
        }

        @Override
        public VertexConsumer setNormal(float x, float y, float z) {
            return this;
        }
    }
}
