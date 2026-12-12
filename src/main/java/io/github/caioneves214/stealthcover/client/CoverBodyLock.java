package io.github.caioneves214.stealthcover.client;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.core.Direction;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ProjectileWeaponItem;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RenderFrameEvent;
import net.neoforged.neoforge.client.event.RenderLevelStageEvent;
import net.neoforged.neoforge.client.event.RenderPlayerEvent;
import org.jetbrains.annotations.Nullable;

/**
 * Which way a player in tall cover is drawn. Against a tall wall the body stands side-on to it, facing left or
 * right along it as the player last walked, and neither body nor head follow the camera. Peeking around a corner the
 * body faces exactly where the player looks, so the bow and the arrow point at the same place.
 *
 * <p>Only the drawing changes: the rotations are swapped around the renderer's call and put back, so movement, camera
 * and network never see them. The side is worked out here from the synced position, so nothing is sent for it.
 *
 * <p>Sides are named for someone with their back to the wall: +1 right, -1 left.
 */
final class CoverBodyLock {
    /** How far the body turns from "back to the wall" towards the side it faces, degrees. 90 is exactly side-on. */
    private static final float BODY_ANGLE = 75;
    /** The same for the head, which looks straight along the wall. */
    private static final float HEAD_ANGLE = 90;
    /**
     * Which way the body turns between the wall pose and its free direction: facing the wall (as most players look at
     * it) it goes by the side it stands on. Directions are read within half a turn of this angle on that side.
     */
    private static final float NEAR_ANGLE = 45;
    /** Ticks to turn from one side to the other, by way of the back to the wall. */
    static final int TURN_TICKS = 7;
    /** Ticks for the lock to come and go: the same as the fade between the crouch and the wall pose... */
    static final int LOCK_TICKS = 8;
    /** ...and as the one between the wall pose and the corner peek. */
    static final int CORNER_TICKS = 6;
    /** Ticks the player must walk one way before the body turns to it. */
    private static final int SIDE_TICKS = 3;
    /** Ticks a bow is drawn in place before the body lets go of the wall: by then a peek has begun where one is possible. */
    private static final int DRAW_IN_PLACE_TICKS = 4;
    /** Horizontal blocks per tick above which a player counts as moving. */
    static final double MOVE_SPEED = 0.02;
    /** Arriving within about 20 degrees of straight at the wall points to neither side. */
    private static final double ARRIVAL_ALONG = 0.35;

    private static final Map<UUID, Lock> LOCKS = new HashMap<>();
    /** The frame is drawing the world. The player on the inventory screen fires the same event and stays free. */
    private static boolean drawingWorld;
    /** Rotations swapped out while a player is drawn, to put back. */
    @Nullable
    private static Saved saved;

    private CoverBodyLock() {}

    private static final class Lock {
        /** +1 or -1; 0 until known. */
        int side;
        /** Ticks walked against {@link #side}. */
        int against;
        /** Where the turn is, -1 (left) to +1 (right) through 0 (back to the wall), linear. */
        float turn;
        float turnPrev;
        /** 0..1: how much of the wall pose's direction applies. */
        float wall;
        float wallPrev;
        /** 0..1: how much the body takes on the direction of the view. */
        float look;
        float lookPrev;
        /** Ticks the weights take to change. */
        int ticks = LOCK_TICKS;
        /** Direction the player's back has to the wall, degrees; kept while the lock fades out of cover. */
        float normalYaw;
        /** Real body yaw relative to {@link #normalYaw}, continuous so the blend never jumps from +180 to -180. */
        float body;
        float bodyPrev;
        boolean walking;
    }

    private record Saved(Player player, float body, float bodyO, float head, float headO, float pitch, float pitchO) {
        void restore() {
            player.yBodyRot = body;
            player.yBodyRotO = bodyO;
            player.yHeadRot = head;
            player.yHeadRotO = headO;
            player.setXRot(pitch);
            player.xRotO = pitchO;
        }
    }

    /**
     * True while the player stands side-on to a tall wall. Not while drawing a bow where no peek is possible (away from
     * the corners): the string arm needs the crouched pose, and the body follows the view as anywhere else.
     */
    static boolean hugsWall(AbstractClientPlayer player) {
        PlayerCoverData data = ModAttachments.cover(player);
        return data.state() == CoverState.IN_COVER && !data.lowCover() && data.wallNormal() != null
                && !(isDrawing(player) && player.getTicksUsingItem() > DRAW_IN_PLACE_TICKS);
    }

    /** A bow or crossbow is being drawn (the use key held with a ranged weapon). */
    static boolean isDrawing(AbstractClientPlayer player) {
        return player.isUsingItem() && player.getUseItem().getItem() instanceof ProjectileWeaponItem;
    }

    /** The side the body faces along the wall: +1 right, -1 left, for someone with their back to it. */
    static int side(Player player) {
        Lock lock = LOCKS.get(player.getUUID());
        return lock == null || lock.side == 0 ? 1 : lock.side;
    }

    /** Walking along the wall (not walking back to it from a corner peek, which faces the other way). */
    static boolean walking(Player player) {
        Lock lock = LOCKS.get(player.getUUID());
        return lock != null && lock.walking;
    }

    /** A direction on the track's axis (-1 or +1) as a side for someone with their back to the wall. */
    static int sideOf(Direction normal, int trackSign) {
        Direction right = normal.getClockWise();
        return trackSign * (right.getStepX() + right.getStepZ());
    }

    static void clear() {
        restore();
        LOCKS.clear();
    }

    static void onClientTick(ClientTickEvent.Post event) {
        restore();
        Minecraft mc = Minecraft.getInstance();
        if (mc.level == null) {
            LOCKS.clear();
            return;
        }
        if (mc.isPaused()) {
            return;
        }
        LOCKS.keySet().removeIf(uuid -> mc.level.getPlayerByUUID(uuid) == null);
        for (AbstractClientPlayer player : mc.level.players()) {
            Lock lock = LOCKS.get(player.getUUID());
            if (lock == null) {
                if (!ModAttachments.stateOf(player).isInCover()) {
                    continue;
                }
                lock = new Lock();
                LOCKS.put(player.getUUID(), lock);
            }
            tick(player, lock);
            if (!ModAttachments.stateOf(player).isInCover() && lock.wall <= 0 && lock.wallPrev <= 0
                    && lock.look <= 0 && lock.lookPrev <= 0) {
                LOCKS.remove(player.getUUID());
            }
        }
    }

    private static void tick(AbstractClientPlayer player, Lock lock) {
        PlayerCoverData data = ModAttachments.cover(player);
        boolean hugging = hugsWall(player);
        boolean corner = data.peekSide() != 0;
        if (data.wallNormal() != null) {
            float yaw = data.wallNormal().toYRot();
            if (yaw != lock.normalYaw) {
                // Another wall: keep the body where it is, seen from the new normal.
                float shift = Mth.wrapDegrees(yaw - lock.normalYaw);
                lock.body -= shift;
                lock.normalYaw = yaw;
            }
            updateSide(player, data, lock, corner);
        } else {
            lock.walking = false;
        }

        lock.bodyPrev = lock.body;
        lock.body += Mth.wrapDegrees(player.yBodyRot - lock.normalYaw - lock.body);
        if (lock.wall <= 0 || lock.wall >= 1) {
            // Whole turns don't show while nothing is being blended with the real body.
            float near = lock.side * NEAR_ANGLE;
            float turns = near + Mth.wrapDegrees(lock.body - near) - lock.body;
            lock.body += turns;
            lock.bodyPrev += turns;
        }

        lock.turnPrev = lock.turn;
        if (lock.wall <= 0) {
            lock.turn = lock.turnPrev = lock.side; // nothing to turn from yet
        } else {
            lock.turn = Mth.approach(lock.turn, lock.side, 2F / TURN_TICKS);
        }

        if (corner) {
            lock.ticks = CORNER_TICKS;
        } else if (!hugging || lock.look <= 0) {
            lock.ticks = LOCK_TICKS;
        }
        lock.wallPrev = lock.wall;
        lock.wall = Mth.approach(lock.wall, hugging ? 1 : 0, 1F / lock.ticks);
        lock.lookPrev = lock.look;
        lock.look = Mth.approach(lock.look, corner ? 1 : 0, 1F / lock.ticks);
    }

    /** The side follows the real movement along the wall, confirmed for a few ticks; standing still keeps it. */
    private static void updateSide(AbstractClientPlayer player, PlayerCoverData data, Lock lock, boolean corner) {
        Direction normal = data.wallNormal();
        CoverTrack track = data.track();
        Direction right = normal.getClockWise();
        double dx = player.getX() - player.xo;
        double dz = player.getZ() - player.zo;
        double along = dx * right.getStepX() + dz * right.getStepZ();
        lock.walking = false;
        if (corner) {
            // Back from the peek the player still faces the corner they leaned out of.
            lock.side = sideOf(normal, data.peekSide());
            lock.against = 0;
            return;
        }
        switch (data.state()) {
            case SLIDING_TO_COVER, COVER_DASH -> {
                double speed = Math.hypot(dx, dz);
                if (speed > MOVE_SPEED) {
                    lock.side = Math.abs(along) > speed * ARRIVAL_ALONG ? (along > 0 ? 1 : -1) : 0;
                }
            }
            case IN_COVER -> {
                if (lock.side == 0) {
                    lock.side = track == null ? 1 : sideOf(normal, track.nearestSide(player.position()));
                }
                boolean returning = track != null && (track.isOutside(player.position())
                        || track.isOutside(new Vec3(player.xo, player.yo, player.zo)));
                if (returning || Math.abs(along) < MOVE_SPEED) {
                    lock.against = 0;
                    return;
                }
                lock.walking = true;
                if (Math.signum(along) == lock.side) {
                    lock.against = 0;
                } else if (++lock.against >= SIDE_TICKS) {
                    lock.side = -lock.side;
                    lock.against = 0;
                }
            }
            default -> lock.against = 0;
        }
    }

    // --- drawing ---

    static void onFrameStart(RenderFrameEvent.Pre event) {
        restore();
        drawingWorld = true;
    }

    static void onRenderLevel(RenderLevelStageEvent event) {
        if (event.getStage() == RenderLevelStageEvent.Stage.AFTER_LEVEL) {
            drawingWorld = false;
        }
    }

    static void onRenderPlayer(RenderPlayerEvent.Pre event) {
        restore();
        Player player = event.getEntity();
        Lock lock = LOCKS.get(player.getUUID());
        if (!drawingWorld || lock == null) {
            return;
        }
        float t = Mth.clamp(event.getPartialTick(), 0, 1);
        float wall = ease(Mth.lerp(t, lock.wallPrev, lock.wall));
        float look = ease(Mth.lerp(t, lock.lookPrev, lock.look));
        if (wall <= 0 && look <= 0) {
            return;
        }
        // Everything is measured from the back to the wall, so blending towards the wall pose never turns the face
        // through the wall.
        float body = Mth.lerp(t, lock.bodyPrev, lock.body);
        float head = body + Mth.wrapDegrees(Mth.rotLerp(t, player.yHeadRotO, player.yHeadRot) - lock.normalYaw - body);
        float turn = Mth.sin(Mth.lerp(t, lock.turnPrev, lock.turn) * Mth.HALF_PI);
        body = Mth.lerp(wall, Mth.lerp(look, body, head), turn * BODY_ANGLE);
        head = Mth.lerp(wall, head, turn * HEAD_ANGLE);
        float pitch = Mth.lerp(wall, Mth.lerp(t, player.xRotO, player.getXRot()), 0);

        saved = new Saved(player, player.yBodyRot, player.yBodyRotO, player.yHeadRot, player.yHeadRotO,
                player.getXRot(), player.xRotO);
        player.yBodyRot = player.yBodyRotO = lock.normalYaw + body;
        player.yHeadRot = player.yHeadRotO = lock.normalYaw + head;
        player.setXRot(pitch);
        player.xRotO = pitch;
    }

    static void onRenderPlayerDone(RenderPlayerEvent.Post event) {
        restore();
    }

    /** Normally from {@link #onRenderPlayerDone}; the other calls cover a render another mod cancelled after us. */
    private static void restore() {
        if (saved != null) {
            saved.restore();
            saved = null;
        }
    }

    private static float ease(float t) {
        return t * t * (3 - 2 * t);
    }
}
