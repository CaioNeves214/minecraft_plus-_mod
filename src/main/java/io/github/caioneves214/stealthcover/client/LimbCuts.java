package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import io.github.caioneves214.stealthcover.client.LimbBend.Joint;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.model.geom.ModelPart;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * The boxes of a limb cut at its joints, and how to draw them bent. Where the cuts fall depends only on the boxes, so they
 * are made once for each model part; a frame only turns the segments, places each corner once and writes the faces, with
 * nothing allocated. A limb has up to three segments, each turned at the joint it hangs from: upper, lower and, in a leg, foot.
 * The unit test {@code LimbCutsTest} holds the vertices to those of the approved drawing.
 */
public final class LimbCuts {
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

    /** The segments, as indices into {@link #places}. */
    private static final int UPPER = 0;
    private static final int LOWER = 1;
    private static final int FOOT = 2;

    private final Joint joint;
    private final Corner[] corners;
    private final Direction[] directions;
    private final Face[] faces;

    // Rewritten by every draw. They belong to one model part, which the game draws from one thread, as it does its pose.
    private final Matrix4f[] places = {new Matrix4f(), new Matrix4f(), new Matrix4f()};
    private final Matrix4f ankle = new Matrix4f();
    private final Vector3f scratch = new Vector3f();

    public LimbCuts(List<ModelPart.Cube> cubes, Joint joint) {
        this.joint = joint;
        Cutter cutter = new Cutter(joint);
        PoseStack.Pose straight = new PoseStack().last();
        for (ModelPart.Cube cube : cubes) {
            cube.compile(straight, cutter, 0, 0, 0);
        }
        this.corners = cutter.corners.toArray(Corner[]::new);
        this.directions = cutter.directions.toArray(Direction[]::new);
        this.faces = cutter.faces.toArray(Face[]::new);
    }

    public Joint joint() {
        return joint;
    }

    /** Draws the limb bent by {@code bend}, on a part turned {@code xRot}, {@code yRot} and {@code zRot} (which its ankle undoes). */
    void draw(float bend, float xRot, float yRot, float zRot, PoseStack.Pose pose, VertexConsumer out, int light, int overlay, int color) {
        places[LOWER].identity().translate(0, joint.at(), 0).rotateX(bend).translate(0, -joint.at(), 0);
        if (joint == Joint.KNEE) {
            turnAnkle(xRot, yRot, zRot, bend);
            places[FOOT].set(places[LOWER]).translate(0, ANKLE, 0).mul(ankle).translate(0, -ANKLE, 0);
        }
        float mitre = -(float) Math.tan(bend / 2);
        for (Corner corner : corners) {
            corner.place(places, mitre, pose, scratch);
        }
        for (Direction direction : directions) {
            direction.turn(places, pose, scratch);
        }
        for (Face face : faces) {
            Direction normal = face.normal;
            for (Point point : face.points) {
                Corner corner = point.corner;
                out.addVertex(corner.px, corner.py, corner.pz, color, point.u, point.v, overlay, light, normal.px, normal.py, normal.pz);
            }
        }
    }

    /**
     * The turn of the ankle that keeps the foot level under a leg turned {@code x}, {@code y} and {@code z} and bent at the
     * knee: it undoes the shin's lean, forward and sideways, as far as an ankle goes.
     */
    private void turnAnkle(float x, float y, float z, float bend) {
        float lean = x + bend;
        float heel = lean - Math.clamp(lean, -ANKLE_BACK, ANKLE_FORWARD);
        float level = Math.clamp((ROLL_UNTIL - Math.abs(lean)) / (ROLL_UNTIL - ROLL_FROM), 0F, 1F);
        ankle.identity().rotateX(-lean).rotateY(-y).rotateZ(-z * level).rotateY(y).rotateX(heel);
    }

    /** What happens to a corner besides turning with its segment. */
    private enum Meet {
        /** Nothing: it is an end of the box. */
        NONE,
        /** It ends the segment above the joint, and runs on to meet the one below. */
        ENDS,
        /** It starts the segment below the joint, as much before it. */
        STARTS,
        /** On the ankle: halfway between where the shin and the foot put it, so that they always meet. */
        SEAM
    }

    /** A corner of the cut boxes, shared by the faces around it, and where the last draw put it. */
    private static final class Corner {
        private final int segment;
        private final Meet meet;
        private final float x;
        private final float y;
        private final float z;
        private float px;
        private float py;
        private float pz;

        Corner(int segment, Meet meet, float x, float y, float z) {
            this.segment = segment;
            this.meet = meet;
            this.x = x;
            this.y = y;
            this.z = z;
        }

        boolean is(int segment, Meet meet, float x, float y, float z) {
            return this.segment == segment && this.meet == meet && this.x == x && this.y == y && this.z == z;
        }

        void place(Matrix4f[] places, float mitre, PoseStack.Pose pose, Vector3f point) {
            if (meet == Meet.SEAM) {
                places[FOOT].transformPosition(x, y, z, point);
                float footX = point.x;
                float footY = point.y;
                float footZ = point.z;
                places[LOWER].transformPosition(x, y, z, point);
                point.set(middle(point.x, footX), middle(point.y, footY), middle(point.z, footZ));
            } else {
                float level = switch (meet) {
                    case ENDS -> y + overlap(mitre);
                    case STARTS -> y - overlap(mitre);
                    default -> y;
                };
                places[segment].transformPosition(x, level, z, point);
            }
            pose.pose().transformPosition(point);
            px = point.x;
            py = point.y;
            pz = point.z;
        }

        private static float middle(float shin, float foot) {
            return org.joml.Math.fma(foot - shin, 0.5F, shin); // rounds as Vector3f#lerp does
        }

        /** How far past the joint the segment above runs here, off the limb's middle, to meet the one below (which starts as much before). */
        private float overlap(float mitre) {
            return Math.clamp(mitre * z, -MAX_TUCK, BLUNT * Math.abs(z));
        }
    }

    /** The way some faces of a segment look, and where the last draw turned it. */
    private static final class Direction {
        private final int segment;
        /** Of a face that fills the gap at the joint: it looks halfway between the upper segment and the lower. */
        private final boolean between;
        private final float x;
        private final float y;
        private final float z;
        private float px;
        private float py;
        private float pz;

        Direction(int segment, boolean between, float x, float y, float z) {
            this.segment = segment;
            this.between = between;
            this.x = x;
            this.y = y;
            this.z = z;
        }

        boolean is(int segment, boolean between, float x, float y, float z) {
            return this.segment == segment && this.between == between && this.x == x && this.y == y && this.z == z;
        }

        void turn(Matrix4f[] places, PoseStack.Pose pose, Vector3f normal) {
            places[segment].transformDirection(x, y, z, normal);
            if (between) {
                float upperX = normal.x;
                float upperY = normal.y;
                float upperZ = normal.z;
                places[segment + 1].transformDirection(x, y, z, normal).add(upperX, upperY, upperZ).normalize();
            }
            pose.transformNormal(normal.x, normal.y, normal.z, normal);
            px = normal.x;
            py = normal.y;
            pz = normal.z;
        }
    }

    private record Point(Corner corner, float u, float v) {}

    private record Face(Direction normal, Point[] points) {}

    private record Vertex(float x, float y, float z, float u, float v, float nx, float ny, float nz) {
        /** The point of the edge to {@code to} that is level with a joint. */
        Vertex at(float joint, Vertex to) {
            float t = (joint - y) / (to.y - y);
            return new Vertex(x + (to.x - x) * t, joint, z + (to.z - z) * t, u + (to.u - u) * t, v + (to.v - v) * t, nx, ny, nz);
        }
    }

    /** Takes the faces of a limb's boxes as the game would draw them and cuts them at the joints. */
    private static final class Cutter implements VertexConsumer {
        /** Where each segment starts, down the limb. */
        private final float[] starts;
        private final List<Vertex> pending = new ArrayList<>(4);
        private final List<Corner> corners = new ArrayList<>();
        private final List<Direction> directions = new ArrayList<>();
        private final List<Face> faces = new ArrayList<>();

        Cutter(Joint joint) {
            this.starts = joint == Joint.KNEE
                    ? new float[] {Float.NEGATIVE_INFINITY, joint.at(), ANKLE}
                    : new float[] {Float.NEGATIVE_INFINITY, joint.at()};
        }

        @Override
        public void addVertex(float x, float y, float z, int color, float u, float v, int overlay, int light, float nx, float ny, float nz) {
            pending.add(new Vertex(x, y, z, u, v, nx, ny, nz));
            if (pending.size() == 4) {
                split(pending);
                pending.clear();
            }
        }

        private void split(List<Vertex> face) {
            for (int s = 0; s < starts.length; s++) {
                boolean last = s + 1 == starts.length;
                List<Vertex> piece = cut(face, starts[s], true);
                piece = last ? piece : cut(piece, starts[s + 1], false);
                if (piece.size() != 4) {
                    continue; // the faces run along the limb or across it: the cuts leave four corners or none
                }
                Vertex any = piece.getFirst();
                Point[] points = new Point[4];
                for (int i = 0; i < 4; i++) {
                    points[i] = point(s, meet(s, piece.get(i).y), piece.get(i));
                }
                faces.add(new Face(direction(s, false, any), points));
                if (s == UPPER) {
                    close(piece);
                }
            }
        }

        private Meet meet(int segment, float y) {
            if (segment == FOOT && y == ANKLE || segment == LOWER && starts.length > FOOT && y == ANKLE) {
                return Meet.SEAM;
            }
            if (segment == LOWER && y == starts[LOWER]) {
                return Meet.STARTS;
            }
            return segment == UPPER && y == starts[LOWER] ? Meet.ENDS : Meet.NONE;
        }

        /** Fills the gap the blunted corner leaves between a face of the upper segment and its continuation in the lower. */
        private void close(List<Vertex> piece) {
            List<Vertex> edge = piece.stream().filter(vertex -> vertex.y == starts[LOWER]).toList();
            if (edge.size() != 2) {
                return;
            }
            Vertex a = edge.get(0);
            Vertex b = edge.get(1);
            faces.add(new Face(direction(UPPER, true, a), new Point[] {
                    point(UPPER, Meet.ENDS, a), point(UPPER, Meet.ENDS, b), point(LOWER, Meet.STARTS, b), point(LOWER, Meet.STARTS, a)}));
        }

        private Point point(int segment, Meet meet, Vertex at) {
            // Shin and foot share the corners of the ankle.
            int owner = meet == Meet.SEAM ? FOOT : segment;
            for (Corner corner : corners) {
                if (corner.is(owner, meet, at.x, at.y, at.z)) {
                    return new Point(corner, at.u, at.v);
                }
            }
            Corner corner = new Corner(owner, meet, at.x, at.y, at.z);
            corners.add(corner);
            return new Point(corner, at.u, at.v);
        }

        private Direction direction(int segment, boolean between, Vertex at) {
            for (Direction direction : directions) {
                if (direction.is(segment, between, at.nx, at.ny, at.nz)) {
                    return direction;
                }
            }
            Direction direction = new Direction(segment, between, at.nx, at.ny, at.nz);
            directions.add(direction);
            return direction;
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
