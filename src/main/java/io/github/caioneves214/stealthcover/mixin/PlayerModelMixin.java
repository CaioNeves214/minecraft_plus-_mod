package io.github.caioneves214.stealthcover.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import io.github.caioneves214.stealthcover.client.ElbowBend;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Bends the arms after Player Animation Library (priority 2001) has posed them, and takes the held item along. */
@Mixin(value = PlayerModel.class, priority = 3000)
public abstract class PlayerModelMixin {
    @Inject(method = "setupAnim(Lnet/minecraft/world/entity/LivingEntity;FFFFF)V", at = @At("TAIL"))
    private void stealthcover$bendArms(LivingEntity entity, float limbSwing, float limbSwingAmount, float age, float headYaw, float headPitch,
                                       CallbackInfo ci) {
        if (entity instanceof AbstractClientPlayer player) {
            ElbowBend.apply((PlayerModel<?>) (Object) this, player);
        }
    }

    @Inject(method = "translateToHand", at = @At("TAIL"))
    private void stealthcover$followForearm(HumanoidArm side, PoseStack poseStack, CallbackInfo ci) {
        PlayerModel<?> self = (PlayerModel<?>) (Object) this;
        ElbowBend.toHand(side == HumanoidArm.LEFT ? self.leftArm : self.rightArm, poseStack);
    }
}
