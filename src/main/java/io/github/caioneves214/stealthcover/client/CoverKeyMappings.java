package io.github.caioneves214.stealthcover.client;

import com.mojang.blaze3d.platform.InputConstants;
import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.network.CoverActionPayload;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;
import net.neoforged.neoforge.client.settings.KeyConflictContext;
import net.neoforged.neoforge.network.PacketDistributor;
import org.lwjgl.glfw.GLFW;

/**
 * Cover keys. Each press only sends an intent; the server decides what happens. The camera key is
 * the exception: it is purely local. Peeking has no key of its own: see {@link CoverAim}.
 */
final class CoverKeyMappings {
    static final KeyMapping COVER = key("cover", GLFW.GLFW_KEY_V);
    private static final KeyMapping CAMERA = key("shoulder_camera", GLFW.GLFW_KEY_B);

    private CoverKeyMappings() {}

    private static KeyMapping key(String name, int code) {
        return new KeyMapping("key.stealthcover." + name, KeyConflictContext.IN_GAME,
                InputConstants.Type.KEYSYM, code, "key.categories.stealthcover");
    }

    static void register(RegisterKeyMappingsEvent event) {
        event.register(COVER);
        event.register(CAMERA);
    }

    static void onClientTick(ClientTickEvent.Post event) {
        if (Minecraft.getInstance().player == null) {
            return;
        }
        while (COVER.consumeClick()) {
            // Taking cover needs Shift held (the server enforces it too); in cover V moves to another cover without it.
            if (ModAttachments.stateOf(Minecraft.getInstance().player).isInCover()
                    || Minecraft.getInstance().player.isShiftKeyDown()) {
                send(CoverActionPayload.Action.TOGGLE_COVER);
            }
        }
        while (CAMERA.consumeClick()) {
            ShoulderCamera.toggle();
        }
    }

    private static void send(CoverActionPayload.Action action) {
        PacketDistributor.sendToServer(new CoverActionPayload(action));
    }
}
