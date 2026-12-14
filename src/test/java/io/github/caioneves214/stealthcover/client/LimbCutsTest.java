package io.github.caioneves214.stealthcover.client;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import com.sun.management.ThreadMXBean;
import io.github.caioneves214.stealthcover.client.LimbBend.Joint;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;
import net.minecraft.client.model.HumanoidArmorModel;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

/** {@link LimbCuts} must give, bit for bit and in the same order, the vertices of the approved drawing ({@link LimbBendReference}). */
class LimbCutsTest {
    private static final int LIGHT = 0x00F000A0;
    private static final int OVERLAY = 0x000A0003;
    private static final int COLOR = 0x80C0FFEE;

    private record Limb(String name, Joint joint, List<ModelPart.Cube> cubes) {
        @Override
        public String toString() {
            return name;
        }
    }

    /** Every box that bends in the game: skin, outer skin layer and both armour layers, plus armour a mod could bring. */
    static Stream<Limb> limbs() {
        List<Limb> limbs = new ArrayList<>();
        for (boolean slim : new boolean[] {false, true}) {
            ModelPart player = LayerDefinition.create(PlayerModel.createMesh(CubeDeformation.NONE, slim), 64, 64).bakeRoot();
            String model = slim ? "slim " : "wide ";
            for (String arm : new String[] {"right_arm", "left_arm", "right_sleeve", "left_sleeve"}) {
                limbs.add(limb(model + arm, Joint.ELBOW, player.getChild(arm)));
            }
            for (String leg : new String[] {"right_leg", "left_leg", "right_pants", "left_pants"}) {
                limbs.add(limb(model + leg, Joint.KNEE, player.getChild(leg)));
            }
        }
        // As in LayerDefinitions: 1.0 for helmet, chestplate and boots, 0.5 for leggings.
        for (float thickness : new float[] {1.0F, 0.5F}) {
            ModelPart armour = LayerDefinition.create(HumanoidArmorModel.createBodyLayer(new CubeDeformation(thickness)), 64, 32).bakeRoot();
            String layer = "armour " + thickness + " ";
            limbs.add(limb(layer + "right_arm", Joint.ELBOW, armour.getChild("right_arm")));
            limbs.add(limb(layer + "left_arm", Joint.ELBOW, armour.getChild("left_arm")));
            limbs.add(limb(layer + "right_leg", Joint.KNEE, armour.getChild("right_leg")));
            limbs.add(limb(layer + "left_leg", Joint.KNEE, armour.getChild("left_leg")));
        }
        // Several boxes: one whole, one above the joint, one below, and one starting and one ending exactly on a cut.
        MeshDefinition mesh = new MeshDefinition();
        mesh.getRoot().addOrReplaceChild("limb", CubeListBuilder.create()
                .texOffs(0, 16).addBox(-2, 0, -2, 4, 12, 4, new CubeDeformation(0.75F))
                .texOffs(16, 0).addBox(-3, -1, -3, 6, 2, 6)
                .texOffs(0, 0).mirror().addBox(-2.5F, 11, -2.5F, 5, 1, 5)
                .texOffs(32, 0).addBox(-1, 4, -4, 2, 2, 1)
                .texOffs(32, 8).addBox(-1, 6, -4, 2, 4, 1)
                .texOffs(32, 16).addBox(2, 10, 1, 1, 2, 3), PartPose.ZERO);
        ModelPart modded = LayerDefinition.create(mesh, 64, 64).bakeRoot().getChild("limb");
        limbs.add(limb("modded elbow", Joint.ELBOW, modded));
        limbs.add(limb("modded knee", Joint.KNEE, modded));
        return limbs.stream();
    }

    private static Limb limb(String name, Joint joint, ModelPart part) {
        List<ModelPart.Cube> cubes = new ArrayList<>();
        part.visit(new PoseStack(), (pose, path, index, cube) -> cubes.add(cube));
        assertTrue(!cubes.isEmpty(), name + " has no box");
        return new Limb(name, joint, cubes);
    }

    /** Where the limb can be drawn: plainly, as a player in the world is (flipped and scaled), and stretched by some mod. */
    private static List<PoseStack.Pose> poses() {
        PoseStack plain = new PoseStack();
        PoseStack world = new PoseStack();
        world.translate(12.3F, -4.7F, 31.9F);
        world.mulPose(Axis.YP.rotationDegrees(137));
        world.scale(-0.9375F, -0.9375F, 0.9375F);
        world.translate(-0.3F, -1.501F, 0.1F);
        world.mulPose(Axis.ZP.rotationDegrees(21));
        world.mulPose(Axis.XP.rotationDegrees(-64));
        PoseStack stretched = new PoseStack();
        stretched.mulPose(Axis.XP.rotationDegrees(33));
        stretched.scale(1.2F, 0.7F, 1.9F);
        return List.of(plain.last(), world.last(), stretched.last());
    }

    /** Both ways, every 5 degrees up to the 2.1 radians a limb can bend, and the least that counts as a bend. */
    private static List<Float> bends() {
        List<Float> bends = new ArrayList<>(List.of(-2.1F, 2.1F, -0.0101F, 0.0101F));
        for (int degrees = -120; degrees <= 120; degrees += 5) {
            if (degrees != 0) {
                bends.add((float) Math.toRadians(degrees));
            }
        }
        return bends;
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("limbs")
    void drawsTheApprovedVertices(Limb limb) {
        // One instance for every angle, as in the game: nothing of a pose may stay for the next.
        LimbCuts cuts = new LimbCuts(limb.cubes, limb.joint);
        Recorder expected = new Recorder();
        Recorder actual = new Recorder();
        for (PoseStack.Pose pose : poses()) {
            for (float bend : bends()) {
                for (int x = -100; x <= 100; x += 20) {
                    for (int y = -35; y <= 35; y += 35) {
                        for (int z = -40; z <= 40; z += 40) {
                            float xRot = (float) Math.toRadians(x);
                            float yRot = (float) Math.toRadians(y);
                            float zRot = (float) Math.toRadians(z);
                            expected.size = 0;
                            actual.size = 0;
                            LimbBendReference.draw(limb.cubes, limb.joint, bend, xRot, yRot, zRot, pose, expected, LIGHT, OVERLAY, COLOR);
                            cuts.draw(bend, xRot, yRot, zRot, pose, actual, LIGHT, OVERLAY, COLOR);
                            if (expected.size == 0 || !Arrays.equals(expected.values, 0, expected.size, actual.values, 0, actual.size)) {
                                String where = limb + ", bend " + bend + ", turned " + x + " " + y + " " + z;
                                assertTrue(expected.size > 0, where);
                                assertArrayEquals(expected.drawn(), actual.drawn(), where);
                            }
                        }
                    }
                }
            }
        }
    }

    /** The boxes of the player's own model, counted by hand, so that the two drawings can't both be missing faces. */
    @ParameterizedTest(name = "{0}")
    @MethodSource("limbs")
    void drawsEveryFace(Limb limb) {
        if (limb.cubes.size() > 1) {
            return;
        }
        Recorder drawn = new Recorder();
        new LimbCuts(limb.cubes, limb.joint).draw(0.8F, 0, 0, 0, new PoseStack().last(), drawn, LIGHT, OVERLAY, COLOR);
        // Two ends, four sides in two or three pieces, and the four strips that close the joint.
        int faces = 2 + 4 * (limb.joint == Joint.KNEE ? 3 : 2) + 4;
        assertEquals(faces * 4 * Recorder.STRIDE, drawn.size);
    }

    @Test
    void allocatesNothing() {
        ThreadMXBean threads = (ThreadMXBean) ManagementFactory.getThreadMXBean();
        PoseStack.Pose pose = poses().get(1);
        Recorder out = new Recorder();
        List<LimbCuts> cuts = limbs().map(limb -> new LimbCuts(limb.cubes, limb.joint)).toList();
        int draws = 2000;
        long allocated = 0;
        for (int round = 0; round < 5; round++) { // the first ones load classes and grow the recorder
            long before = threads.getCurrentThreadAllocatedBytes();
            for (int limb = 0; limb < cuts.size(); limb++) {
                for (int i = 0; i < draws; i++) {
                    out.size = 0;
                    cuts.get(limb).draw(0.5F + i * 0.0005F, 0.3F, 0.1F, -0.1F, pose, out, LIGHT, OVERLAY, COLOR);
                }
            }
            allocated = threads.getCurrentThreadAllocatedBytes() - before;
        }
        assertTrue(allocated < draws, "bytes allocated by " + draws * cuts.size() + " draws: " + allocated);
    }

    /** Keeps everything the drawing sends out, one float after the other. */
    private static final class Recorder implements VertexConsumer {
        private static final int STRIDE = 11;

        private float[] values = new float[1024];
        private int size;

        float[] drawn() {
            return Arrays.copyOf(values, size);
        }

        @Override
        public void addVertex(float x, float y, float z, int color, float u, float v, int overlay, int light, float nx, float ny, float nz) {
            if (size + STRIDE > values.length) {
                values = Arrays.copyOf(values, values.length * 2);
            }
            put(x);
            put(y);
            put(z);
            put(color);
            put(u);
            put(v);
            put(overlay);
            put(light);
            put(nx);
            put(ny);
            put(nz);
        }

        private void put(float value) {
            values[size++] = value;
        }

        @Override
        public VertexConsumer addVertex(float x, float y, float z) {
            throw new UnsupportedOperationException();
        }

        @Override
        public VertexConsumer setColor(int red, int green, int blue, int alpha) {
            throw new UnsupportedOperationException();
        }

        @Override
        public VertexConsumer setUv(float u, float v) {
            throw new UnsupportedOperationException();
        }

        @Override
        public VertexConsumer setUv1(int u, int v) {
            throw new UnsupportedOperationException();
        }

        @Override
        public VertexConsumer setUv2(int u, int v) {
            throw new UnsupportedOperationException();
        }

        @Override
        public VertexConsumer setNormal(float x, float y, float z) {
            throw new UnsupportedOperationException();
        }
    }
}
