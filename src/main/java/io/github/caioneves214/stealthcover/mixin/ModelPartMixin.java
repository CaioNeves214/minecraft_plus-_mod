package io.github.caioneves214.stealthcover.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import io.github.caioneves214.stealthcover.client.ElbowBend;
import java.util.List;
import net.minecraft.client.model.geom.ModelPart;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Lets a model part be bent in the middle ({@link ElbowBend}); one that isn't is drawn as always. */
@Mixin(ModelPart.class)
public abstract class ModelPartMixin implements ElbowBend.Part {
    @Shadow
    @Final
    private List<ModelPart.Cube> cubes;

    @Unique
    private float stealthcover$bend;

    @Override
    public float stealthcover$bend() {
        return stealthcover$bend;
    }

    @Override
    public void stealthcover$setBend(float bend) {
        stealthcover$bend = bend;
    }

    @Inject(method = "copyFrom", at = @At("TAIL"))
    private void stealthcover$copyBend(ModelPart other, CallbackInfo ci) {
        stealthcover$bend = ((ElbowBend.Part) (Object) other).stealthcover$bend();
    }

    @Inject(method = "compile", at = @At("HEAD"), cancellable = true)
    private void stealthcover$drawBent(PoseStack.Pose pose, VertexConsumer buffer, int light, int overlay, int color, CallbackInfo ci) {
        if (ElbowBend.isBent(stealthcover$bend)) {
            ElbowBend.draw(cubes, stealthcover$bend, pose, buffer, light, overlay, color);
            ci.cancel();
        }
    }
}
