package io.github.caioneves214.stealthcover.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import io.github.caioneves214.stealthcover.client.LimbBend;
import io.github.caioneves214.stealthcover.client.LimbCuts;
import java.util.List;
import net.minecraft.client.model.geom.ModelPart;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Lets a model part be bent at its joint ({@link LimbBend}); one that isn't is drawn as always. */
@Mixin(ModelPart.class)
public abstract class ModelPartMixin implements LimbBend.Part {
    @Shadow
    @Final
    private List<ModelPart.Cube> cubes;

    @Unique
    private float stealthcover$bend;

    @Unique
    private LimbBend.Joint stealthcover$joint = LimbBend.Joint.ELBOW;

    @Unique
    private LimbCuts stealthcover$cuts;

    @Override
    public float stealthcover$bend() {
        return stealthcover$bend;
    }

    @Override
    public LimbBend.Joint stealthcover$joint() {
        return stealthcover$joint;
    }

    @Override
    public void stealthcover$setBend(float bend, LimbBend.Joint joint) {
        stealthcover$bend = bend;
        stealthcover$joint = joint;
    }

    @Override
    public LimbCuts stealthcover$cuts() {
        if (stealthcover$cuts == null || stealthcover$cuts.joint() != stealthcover$joint) {
            stealthcover$cuts = new LimbCuts(cubes, stealthcover$joint);
        }
        return stealthcover$cuts;
    }

    @Inject(method = "copyFrom", at = @At("TAIL"))
    private void stealthcover$copyBend(ModelPart other, CallbackInfo ci) {
        LimbBend.Part part = (LimbBend.Part) (Object) other;
        stealthcover$setBend(part.stealthcover$bend(), part.stealthcover$joint());
    }

    @Inject(method = "compile", at = @At("HEAD"), cancellable = true)
    private void stealthcover$drawBent(PoseStack.Pose pose, VertexConsumer buffer, int light, int overlay, int color, CallbackInfo ci) {
        if (LimbBend.isBent(stealthcover$bend)) {
            LimbBend.draw((ModelPart) (Object) this, pose, buffer, light, overlay, color);
            ci.cancel();
        }
    }
}
