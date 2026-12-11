package io.github.caioneves214.stealthcover.mixin;

import io.github.caioneves214.stealthcover.client.ShoulderCamera;
import net.minecraft.client.Camera;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Vanilla's third-person camera only moves straight back; NeoForge has an event for the distance but none
 * for a sideways shift. This adds that shift at the end of {@code setup}, when the camera is already in
 * place. All the logic lives in {@link ShoulderCamera}; the mixin is client-only.
 */
@Mixin(Camera.class)
public abstract class CameraMixin {
    @Shadow
    protected abstract void setPosition(double x, double y, double z);

    @Inject(method = "setup", at = @At("TAIL"))
    private void stealthcover$shoulder(BlockGetter level, Entity entity, boolean detached, boolean thirdPersonReverse,
                                       float partialTick, CallbackInfo ci) {
        // thirdPersonReverse is the front view: the shoulder only exists in the back view.
        if (!detached || thirdPersonReverse || !ShoulderCamera.active()) {
            return;
        }
        Camera self = (Camera) (Object) this;
        Vec3 position = ShoulderCamera.shifted(level, entity, self.getPosition(), self.getLeftVector(), partialTick);
        this.setPosition(position.x, position.y, position.z);
    }
}
