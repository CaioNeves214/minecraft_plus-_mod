package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.network.CoverStateSyncPayload;
import io.github.caioneves214.stealthcover.network.SuspicionSyncPayload;
import it.unimi.dsi.fastutil.ints.Int2FloatMap;
import it.unimi.dsi.fastutil.ints.Int2FloatMaps;
import it.unimi.dsi.fastutil.ints.Int2FloatOpenHashMap;
import it.unimi.dsi.fastutil.ints.IntOpenHashSet;
import net.minecraft.client.Minecraft;
import net.minecraft.world.entity.player.Player;

/** Client side of the S2C payloads. Runs on the client main thread. */
public final class ClientPayloadHandler {
    /** Latest detectionLevel per mob id, read by the suspicion HUD (Etapa 4). */
    private static final Int2FloatOpenHashMap SUSPICION = new Int2FloatOpenHashMap();
    /** Mobs that reached 1.0 and have not been back to 0 since: the server's `engaged`. */
    private static final IntOpenHashSet ENGAGED = new IntOpenHashSet();

    /** Mobs that see the player right now: only their arrows follow them, the others stay where they last saw the player. */
    private static final IntOpenHashSet SEEN = new IntOpenHashSet();

    private ClientPayloadHandler() {}

    public static void handleCoverState(CoverStateSyncPayload payload) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.level != null && mc.level.getEntity(payload.entityId()) instanceof Player player) {
            ModAttachments.cover(player).applySync(payload.state(), payload.wallNormal().orElse(null), payload.lowCover(),
                    payload.track().orElse(null), payload.path(), payload.peekSide());
            // Same hitbox as the server: EntityEvent.Size reads the state we just stored.
            player.refreshDimensions();
        }
    }

    public static void handleSuspicion(SuspicionSyncPayload payload) {
        if (payload.level() <= 0.0F) {
            SUSPICION.remove(payload.mobId());
            ENGAGED.remove(payload.mobId());
            SEEN.remove(payload.mobId());
        } else {
            if (payload.seen()) {
                SEEN.add(payload.mobId());
            } else {
                SEEN.remove(payload.mobId());
            }
            SUSPICION.put(payload.mobId(), payload.level());
            if (payload.level() >= 1.0F) {
                ENGAGED.add(payload.mobId());
            }
        }
    }

    /** True from the moment the mob saw the player until it forgets (level back to 0), like `engaged` on the server. */
    public static boolean engaged(int mobId) {
        return ENGAGED.contains(mobId);
    }

    /** True while the mob has the player in sight (as of the last sync). */
    public static boolean seen(int mobId) {
        return SEEN.contains(mobId);
    }

    public static Int2FloatMap suspicion() {
        return Int2FloatMaps.unmodifiable(SUSPICION);
    }

    /** Called on disconnect so stale mob ids don't leak into the next world. */
    public static void clear() {
        SUSPICION.clear();
        ENGAGED.clear();
        SEEN.clear();
    }
}
