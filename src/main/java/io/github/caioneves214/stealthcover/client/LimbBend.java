package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import com.zigythebird.playeranim.api.PlayerAnimationAccess;
import com.zigythebird.playeranimcore.animation.layered.IAnimation;
import com.zigythebird.playeranimcore.bones.PlayerAnimBone;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.player.AbstractClientPlayer;

/**
 * Elbows and knees for the player model. Player Animation Library reads a {@code bend} for each limb from the animations,
 * but draws nothing with it on this version of the game: here the limb's box is cut at the joint ({@link LimbCuts}) and its
 * lower half turned, with the cut on the plane halfway between the two, so the skin stays closed, and the outer corner
 * blunted like a kneecap. A bent leg has an ankle too, which keeps the foot flat on the ground. The outer skin layer and the
 * armour copy the limb's pose ({@code ModelPart#copyFrom}) and so its bend, which folds a chestplate's sleeve, leggings and
 * boots along; the item in the hand follows through {@link #toHand}. Render-only.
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

        float at() {
            return at;
        }
    }

    /** Holds the bend of a part, in radians, signed like the part's own X rotation: negative brings the lower half forward. */
    public interface Part {
        float stealthcover$bend();

        Joint stealthcover$joint();

        void stealthcover$setBend(float bend, Joint joint);

        /** The part's boxes cut at its joint: made the first time it bends, then kept. */
        LimbCuts stealthcover$cuts();
    }

    private static final float MIN_BEND = 0.01F;
    /** Past this the inner edge of the cut would run through the shoulder or the hip. */
    private static final float MAX_BEND = 2.1F;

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

    /** Draws the boxes of a limb bent at its joint, in place of {@code ModelPart#compile}. */
    public static void draw(ModelPart part, PoseStack.Pose pose, VertexConsumer out, int light, int overlay, int color) {
        Part limb = (Part) (Object) part;
        limb.stealthcover$cuts().draw(limb.stealthcover$bend(), part.xRot, part.yRot, part.zRot, pose, out, light, overlay, color);
    }
}
