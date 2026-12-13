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
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Elbows and knees for the player model. Player Animation Library reads a {@code bend} for each limb from the animations,
 * but draws nothing with it on this version of the game: here the limb's box is cut at the joint and its lower half turned,
 * with the cut on the plane halfway between the two, so the skin stays closed, and the outer corner blunted like a kneecap. A
 * bent leg has an ankle too, which keeps the foot flat on the ground. The outer skin layer and the armour copy the limb's pose ({@code ModelPart#copyFrom}) and so
 * its bend, which folds a chestplate's sleeve, leggings and boots along; the item in the hand follows through
 * {@link #toHand}. Render-only.
 */
public final class LimbBend {
    /** Where a limb bends, in blocks from its pivot: in the middle of the box, as in the Blockbench model. */
    public enum Joint {
        ELBOW(4 / 16F),
        KNEE(6 / 16F);

        private final float at;

        Joint(float at) {
            this.at = at;
        }
    }

    /** Holds the bend of a part, in radians, signed like the part's own X rotation: negative brings the lower half forward. */
    public interface Part {
        float stealthcover$bend();

        Joint stealthcover$joint();

        void stealthcover$setBend(float bend, Joint joint);
    }

    private static final float MIN_BEND = 0.01F;
    /** Past this the inner edge of the cut would run through the shoulder or the hip. */
    private static final float MAX_BEND = 2.1F;
    /** From a leg's pivot to its ankle. */
    private static final float ANKLE = 10 / 16F;
    /** How far the outer corner of a bent joint may stick out, for each block the box is thick from its middle. */
    private static final float BLUNT = 0.42F;
    /** The same for the inner corner, in blocks: a thick armour plate folded sharply would otherwise cross the whole half. */
    private static final float MAX_TUCK = 3.4F / 16;
    /** How far an ankle gives, with the shin leaning forward and back; past that the heel comes up, or the toes. */
    private static final float ANKLE_FORWARD = (float) Math.toRadians(40);
    private static final float ANKLE_BACK = (float) Math.toRadians(30);
    /** Sideways the foot stays level on tiptoe too, up to a shin lying down. */
    private static final float ROLL_FROM = (float) Math.toRadians(65);
    private static final float ROLL_UNTIL = (float) Math.toRadians(90);

    private LimbBend() {}

    /** Gives the limbs the bend of the cover animation playing on {@code player}; straight without one. */
    public static void apply(PlayerModel<?> model, AbstractClientPlayer player) {
        Minecraft mc = Minecraft.getInstance();
        // In first person the arms are drawn straight, by themselves, with this same model.
        boolean firstPerson = player == mc.getCameraEntity() && mc.options.getCameraType().isFirstPerson();
        IAnimation layer = firstPerson ? null : PlayerAnimationAccess.getPlayerAnimationLayer(player, CoverAnimations.LAYER);
        bend(layer, "right_arm", Joint.ELBOW, model.rightArm, model.rightSleeve);
        bend(layer, "left_arm", Joint.ELBOW, model.leftArm, model.leftSleeve);
        bend(layer, "right_leg", Joint.KNEE, model.rightLeg, model.rightPants);
        bend(layer, "left_leg", Joint.KNEE, model.leftLeg, model.leftPants);
    }

    private static void bend(IAnimation layer, String bone, Joint joint, ModelPart limb, ModelPart outerSkin) {
        float bend = 0;
        if (layer != null && layer.isActive()) {
            bend = Math.clamp(layer.get3DTransform(new PlayerAnimBone(bone)).getBend(), -MAX_BEND, MAX_BEND);
        }
        ((Part) (Object) limb).stealthcover$setBend(bend, joint);
        ((Part) (Object) outerSkin).stealthcover$setBend(bend, joint);
    }

    public static boolean isBent(float bend) {
        return Math.abs(bend) > MIN_BEND;
    }

    /** Moves from the straight arm's space to that of its forearm, where the hand is. */
    public static void toHand(ModelPart arm, PoseStack poseStack) {
        float bend = ((Part) (Object) arm).stealthcover$bend();
        if (isBent(bend)) {
            poseStack.translate(0, Joint.ELBOW.at, 0);
            poseStack.mulPose(Axis.XP.rotation(bend));
            poseStack.translate(0, -Joint.ELBOW.at, 0);
        }
    }

    /**
     * The turn of the ankle that keeps the foot level under a leg turned {@code x}, {@code y} and {@code z} and bent at the
     * knee: it undoes the shin's lean, forward and sideways, as far as an ankle goes.
     */
    private static Matrix4f ankle(float x, float y, float z, float bend) {
        float lean = x + bend;
        float heel = lean - Math.clamp(lean, -ANKLE_BACK, ANKLE_FORWARD);
        float level = Math.clamp((ROLL_UNTIL - Math.abs(lean)) / (ROLL_UNTIL - ROLL_FROM), 0F, 1F);
        return new Matrix4f().rotateX(-lean).rotateY(-y).rotateZ(-z * level).rotateY(y).rotateX(heel);
    }

    /** Draws the boxes of a limb bent at its joint, in place of {@code ModelPart#compile}. */
    public static void draw(ModelPart part, List<ModelPart.Cube> cubes, PoseStack.Pose pose, VertexConsumer out, int light, int overlay,
                            int color) {
        float bend = ((Part) (Object) part).stealthcover$bend();
        Joint joint = ((Part) (Object) part).stealthcover$joint();
        Quads quads = new Quads();
        PoseStack.Pose straight = new PoseStack().last();
        for (ModelPart.Cube cube : cubes) {
            cube.compile(straight, quads, light, overlay, color);
        }
        // The limb in segments, each turned at the joint it hangs from.
        Segment[] limb = new Segment[joint == Joint.KNEE ? 3 : 2];
        limb[0] = new Segment(Float.NEGATIVE_INFINITY, 0, new Matrix4f(), false);
        limb[1] = limb[0].next(joint.at, bend);
        if (joint == Joint.KNEE) {
            limb[2] = limb[1].ankle(ankle(part.xRot, part.yRot, part.zRot, bend));
        }
        Pen pen = new Pen(pose, out, light, overlay, color);
        List<Vertex> all = quads.vertices;
        for (int i = 0; i + 3 < all.size(); i += 4) {
            List<Vertex> face = all.subList(i, i + 4);
            for (int s = 0; s < limb.length; s++) {
                Segment next = s + 1 < limb.length ? limb[s + 1] : null;
                List<Vertex> piece = cut(face, limb[s].from, true);
                piece = next == null ? piece : cut(piece, next.from, false);
                if (piece.size() != 4) {
                    continue; // the faces run along the limb or across it: the cuts leave four corners or none
                }
                for (Vertex vertex : piece) {
                    if (limb[s].ankle && vertex.y == ANKLE || next != null && next.ankle && vertex.y == ANKLE) {
                        pen.seam(limb[1], limb[2], limb[s], vertex);
                        continue;
                    }
                    pen.put(limb[s], next, vertex, vertex.y == limb[s].from, next != null && vertex.y == next.from);
                }
                if (next != null && !next.ankle) {
                    pen.close(limb[s], next, piece);
                }
            }
        }
    }

    /** A straight stretch of a limb: where it starts, the angle it makes there with the one before, and where that puts it. */
    private record Segment(float from, float angle, Matrix4f place, boolean ankle) {
        Segment next(float at, float angle) {
            return new Segment(at, angle, new Matrix4f(place).translate(0, at, 0).rotateX(angle).translate(0, -at, 0), false);
        }

        Segment ankle(Matrix4f turn) {
            return new Segment(ANKLE, 0, new Matrix4f(place).translate(0, ANKLE, 0).mul(turn).translate(0, -ANKLE, 0), true);
        }

        /** How far past the joint the segment before runs, {@code z} off the limb's middle, to meet this one (which starts as much before). */
        float overlap(float z) {
            float mitre = -(float) Math.tan(angle / 2) * z;
            return Math.clamp(mitre, -MAX_TUCK, BLUNT * Math.abs(z));
        }
    }

    private record Vertex(float x, float y, float z, float u, float v, float nx, float ny, float nz) {
        /** The point of the edge to {@code to} that is level with a joint. */
        Vertex at(float joint, Vertex to) {
            float t = (joint - y) / (to.y - y);
            return new Vertex(x + (to.x - x) * t, joint, z + (to.z - z) * t, u + (to.u - u) * t, v + (to.v - v) * t, nx, ny, nz);
        }
    }

    /** The part of a face below ({@code lower}) or above a joint. */
    private static List<Vertex> cut(List<Vertex> face, float joint, boolean lower) {
        List<Vertex> kept = new ArrayList<>(4);
        for (int i = 0; i < face.size(); i++) {
            Vertex a = face.get(i);
            Vertex b = face.get((i + 1) % face.size());
            boolean aIn = lower ? a.y >= joint : a.y <= joint;
            boolean bIn = lower ? b.y >= joint : b.y <= joint;
            if (aIn) {
                kept.add(a);
            }
            if (aIn != bIn && a.y != joint && b.y != joint) {
                kept.add(a.at(joint, b));
            }
        }
        // A face that only touches the joint belongs to the other side.
        return kept.stream().allMatch(vertex -> vertex.y == joint) ? List.of() : kept;
    }

    /** Puts the corners of a limb's faces where its segments are. */
    private record Pen(PoseStack.Pose pose, VertexConsumer out, int light, int overlay, int color) {
        /** A corner of a face of {@code segment}, on the joint it starts or ends at if so. */
        void put(Segment segment, Segment next, Vertex vertex, boolean starts, boolean ends) {
            float y = vertex.y;
            if (starts) {
                y -= segment.overlap(vertex.z);
            } else if (ends) {
                y += next.overlap(vertex.z);
            }
            Vector3f normal = segment.place.transformDirection(vertex.nx, vertex.ny, vertex.nz, new Vector3f());
            put(segment, vertex, y, normal);
        }

        /** A corner on the ankle: halfway between where the shin and the foot put it, so that they always meet. */
        void seam(Segment shin, Segment foot, Segment owner, Vertex vertex) {
            Vector3f point = shin.place.transformPosition(vertex.x, vertex.y, vertex.z, new Vector3f())
                    .lerp(foot.place.transformPosition(vertex.x, vertex.y, vertex.z, new Vector3f()), 0.5F);
            put(point, vertex, owner.place.transformDirection(vertex.nx, vertex.ny, vertex.nz, new Vector3f()));
        }

        private void put(Segment segment, Vertex vertex, float y, Vector3f normal) {
            put(segment.place.transformPosition(vertex.x, y, vertex.z, new Vector3f()), vertex, normal);
        }

        private void put(Vector3f point, Vertex vertex, Vector3f normal) {
            pose.pose().transformPosition(point);
            Vector3f turned = pose.transformNormal(normal.x, normal.y, normal.z, new Vector3f());
            out.addVertex(point.x, point.y, point.z, color, vertex.u, vertex.v, overlay, light, turned.x, turned.y, turned.z);
        }

        /** Fills the gap the blunted corner leaves between a face of {@code segment} and its continuation in {@code next}. */
        void close(Segment segment, Segment next, List<Vertex> piece) {
            List<Vertex> edge = piece.stream().filter(vertex -> vertex.y == next.from).toList();
            if (edge.size() != 2) {
                return;
            }
            Vertex a = edge.get(0);
            Vertex b = edge.get(1);
            Vector3f normal = segment.place.transformDirection(a.nx, a.ny, a.nz, new Vector3f())
                    .add(next.place.transformDirection(a.nx, a.ny, a.nz, new Vector3f())).normalize();
            put(segment, a, a.y + next.overlap(a.z), normal);
            put(segment, b, b.y + next.overlap(b.z), normal);
            put(next, b, b.y - next.overlap(b.z), normal);
            put(next, a, a.y - next.overlap(a.z), normal);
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
