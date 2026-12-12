package io.github.caioneves214.stealthcover.cover;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.Mth;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.VoxelShape;
import org.jetbrains.annotations.Nullable;

/**
 * Finds cover faces from the real collision shapes ({@code getCollisionShape}), never assuming
 * full cubes. Only called on events (cover entry, dash, column change), never every tick.
 */
public final class CoverScanner {
    public static final double ENTRY_RADIUS = 3.5;
    public static final double DASH_RANGE = 7.0;

    /** A wall must be at least this high to hide the 1.0 hitbox (eye at 0.85). Rules out slabs. */
    private static final double MIN_HEIGHT = 0.9;
    /** Below this height the peeking eye sees over the wall: low cover. */
    private static final double LOW_BELOW = CoverState.PEEKING.dimensions().eyeHeight();
    /** Minimum width along the wall (rules out a lone fence post). */
    private static final double MIN_WIDTH = 0.5;
    private static final double HALF_WIDTH = 0.3;
    private static final double GAP = 0.01;
    /** How far the edge-lock bounds are searched on each side. */
    private static final int MAX_EXTENT = 32;
    private static final double STEP_HEIGHT = 0.6;
    /** A face whose stand point is at least this far ahead of the view (cosine, about 72 degrees) is "in front". */
    private static final double FRONT_DOT = 0.3;
    /** Below this cosine the face is behind the player. */
    private static final double BEHIND_DOT = -0.3;
    /** A face behind the player counts only when they are already at it (leaning on the wall, facing away). */
    private static final double BEHIND_REACH = 1.0;
    /** Added to the score of a face beside the view, so any face in front wins over it whatever the distance. */
    private static final double BESIDE_PENALTY = 100;

    private CoverScanner() {}

    /** A cover to move into: wall data, the line to slide on and where to arrive. */
    public record Spot(Direction normal, boolean low, CoverTrack track, Vec3 stand) {}

    /** A cover-to-cover dash: destination and the waypoints that lead there. */
    public record Dash(Spot spot, List<Vec3> path) {}

    /** One block column of a wall, as seen from the side its normal points to. */
    private record Column(int x, int z, double face, double min, double max, double height) {
        boolean low() {
            return height < LOW_BELOW;
        }
    }

    // --- cover entry ---

    /**
     * The cover face the player means within {@link #ENTRY_RADIUS}, or null: the nearest one in front of the view;
     * if none, the nearest beside it; a face behind only when the player is already at it. A wall at their back must
     * never win over (or replace) the one they are looking at.
     */
    @Nullable
    public static Spot findNearest(Level level, Vec3 pos, float yaw) {
        Vec3 look = Vec3.directionFromRotation(0, yaw);
        int reach = Mth.ceil(ENTRY_RADIUS) + 1;
        int px = Mth.floor(pos.x);
        int pz = Mth.floor(pos.z);
        Column best = null;
        Direction bestNormal = null;
        Vec3 bestStand = null;
        double bestScore = Double.MAX_VALUE;

        for (int x = px - reach; x <= px + reach; x++) {
            for (int z = pz - reach; z <= pz + reach; z++) {
                for (Direction normal : Direction.Plane.HORIZONTAL) {
                    Column column = column(level, x, z, pos.y, normal);
                    if (column == null) {
                        continue;
                    }
                    boolean alongX = normal.getAxis() == Direction.Axis.Z;
                    double step = normal.getAxisDirection().getStep();
                    double across = alongX ? pos.z : pos.x;
                    if ((across - column.face) * step < 0) {
                        continue; // the player is behind this face
                    }
                    double line = column.face + step * (HALF_WIDTH + GAP);
                    double along = clampTo(column, alongX ? pos.x : pos.z);
                    Vec3 stand = alongX ? new Vec3(along, pos.y, line) : new Vec3(line, pos.y, along);
                    double distance = horizontalDistance(pos, stand);
                    double aim = distance < 1.0E-3 ? 1
                            : (look.x * (stand.x - pos.x) + look.z * (stand.z - pos.z)) / distance;
                    if (aim < BEHIND_DOT && distance > BEHIND_REACH) {
                        continue; // behind the player and out of reach: not what they are looking at
                    }
                    double score = distance + (aim >= FRONT_DOT ? 0 : BESIDE_PENALTY);
                    if (distance <= ENTRY_RADIUS && score < bestScore
                            && standable(level, stand) && clearSegment(level, pos, stand)) {
                        best = column;
                        bestNormal = normal;
                        bestStand = stand;
                        bestScore = score;
                    }
                }
            }
        }
        return best == null ? null : spot(level, best, bestNormal, bestStand);
    }

    // --- cover-to-cover dash ---

    /**
     * Walks the horizontal aim direction up to {@link #DASH_RANGE} blocks and returns the first
     * cover that can actually be reached, skipping the current wall.
     */
    @Nullable
    public static Dash findDash(Level level, Vec3 pos, float yaw, CoverTrack current, Direction currentNormal) {
        Vec3 aim = Vec3.directionFromRotation(0, yaw);
        int prevX = Mth.floor(pos.x);
        int prevZ = Mth.floor(pos.z);
        for (double d = 0.1; d <= DASH_RANGE + 1; d += 0.1) {
            double hx = pos.x + aim.x * d;
            double hz = pos.z + aim.z * d;
            int x = Mth.floor(hx);
            int z = Mth.floor(hz);
            if (x == prevX && z == prevZ) {
                continue;
            }
            // The face the aim ray entered through.
            Direction normal;
            if (x != prevX && (z == prevZ || Math.abs(aim.x) >= Math.abs(aim.z))) {
                normal = x > prevX ? Direction.WEST : Direction.EAST;
            } else {
                normal = z > prevZ ? Direction.NORTH : Direction.SOUTH;
            }
            prevX = x;
            prevZ = z;

            Column column = column(level, x, z, pos.y, normal);
            if (column == null || isPartOf(column, current, currentNormal)) {
                continue;
            }
            boolean alongX = normal.getAxis() == Direction.Axis.Z;
            double line = column.face + normal.getAxisDirection().getStep() * (HALF_WIDTH + GAP);
            double along = clampTo(column, alongX ? hx : hz);
            Vec3 stand = alongX ? new Vec3(along, pos.y, line) : new Vec3(line, pos.y, along);
            double distance = horizontalDistance(pos, stand);
            if (distance < 1.0 || distance > DASH_RANGE || !standable(level, stand)) {
                continue;
            }
            List<Vec3> path = planPath(level, pos, stand, current);
            if (path != null) {
                return new Dash(spot(level, column, normal, stand), path);
            }
        }
        return null;
    }

    /** Straight line if clear, otherwise around the nearest corner of the current cover. */
    @Nullable
    private static List<Vec3> planPath(Level level, Vec3 from, Vec3 to, CoverTrack current) {
        if (clearSegment(level, from, to)) {
            return List.of(to);
        }
        double a = current.along(from);
        // One step past the corner: from the centre limit to fully beside the wall.
        double beyond = a - current.min() < current.max() - a
                ? current.min() - (2 * HALF_WIDTH + GAP)
                : current.max() + (2 * HALF_WIDTH + GAP);
        Vec3 out = current.vec(beyond, from.y, current.line());
        if (!clearSegment(level, from, out)) {
            return null;
        }
        if (clearSegment(level, out, to)) {
            return List.of(out, to);
        }
        Vec3 past = current.vec(beyond, from.y, current.across(to));
        if (clearSegment(level, out, past) && clearSegment(level, past, to)) {
            return List.of(out, past, to);
        }
        return null;
    }

    private static boolean isPartOf(Column column, CoverTrack track, Direction normal) {
        double face = track.line() - normal.getAxisDirection().getStep() * (HALF_WIDTH + GAP);
        int wall = Mth.floor(face - normal.getAxisDirection().getStep() * 0.05);
        int across = track.alongX() ? column.z : column.x;
        int along = track.alongX() ? column.x : column.z;
        return across == wall && along + 1 > track.min() - HALF_WIDTH && along < track.max() + HALF_WIDTH;
    }

    // --- cached cover checks ---

    /**
     * Re-reads the single wall column at {@code pos} (edge transition or periodic check).
     *
     * @return whether that column is low cover, or null if there is no wall there any more
     */
    @Nullable
    public static Boolean lowCoverAt(Level level, CoverTrack track, Direction normal, Vec3 pos) {
        double step = normal.getAxisDirection().getStep();
        // A point just inside the wall.
        double inside = track.line() - step * (HALF_WIDTH + GAP + 0.05);
        int along = Mth.floor(track.along(pos));
        int x = Mth.floor(track.alongX() ? along : inside);
        int z = Mth.floor(track.alongX() ? inside : along);
        Column column = column(level, x, z, track.y(), normal);
        return column == null ? null : column.low();
    }

    /**
     * Can the player at {@code pos} step out of the corner {@code side} (a corner peek): the whole way free for the
     * peeking hitbox, with floor at the end. An inner corner, a block beside the wall or a hole refuse it.
     */
    public static boolean canStepOut(Level level, CoverTrack track, Vec3 pos, int side) {
        double height = CoverState.PEEKING.dimensions().height();
        Vec3 from = new Vec3(pos.x, track.y(), pos.z);
        Vec3 out = track.vec(track.leanAlong(side), track.y(), track.line());
        return level.noCollision(box(from, HALF_WIDTH - 1.0E-3, 0.001, height)
                .minmax(box(out, HALF_WIDTH - 1.0E-3, 0.001, height))) && hasFloor(level, out);
    }

    // --- geometry ---

    /** Expands a column into the whole wall segment around it. */
    private static Spot spot(Level level, Column start, Direction normal, Vec3 stand) {
        boolean alongX = normal.getAxis() == Direction.Axis.Z;
        double line = start.face + normal.getAxisDirection().getStep() * (HALF_WIDTH + GAP);
        double low = extend(level, start, normal, line, stand.y, -1).min;
        double high = extend(level, start, normal, line, stand.y, 1).max;
        double min = low + HALF_WIDTH;
        double max = high - HALF_WIDTH;
        if (min > max) {
            min = max = (low + high) / 2;
        }
        CoverTrack track = new CoverTrack(alongX, line, min, max, stand.y);
        Vec3 clamped = track.closest(stand);
        return new Spot(normal, start.low(), track, clamped);
    }

    /** The last column in {@code dir} that continues the wall and has room and floor in front. */
    private static Column extend(Level level, Column start, Direction normal, double line, double y, int dir) {
        boolean alongX = normal.getAxis() == Direction.Axis.Z;
        Column last = start;
        for (int i = 1; i <= MAX_EXTENT; i++) {
            Column next = column(level, start.x + (alongX ? i * dir : 0), start.z + (alongX ? 0 : i * dir), y, normal);
            if (next == null || Math.abs(next.face - start.face) > 0.2) {
                break;
            }
            double gap = dir > 0 ? next.min - last.max : last.min - next.max;
            double along = (next.min + next.max) / 2;
            Vec3 front = alongX ? new Vec3(along, y, line) : new Vec3(line, y, along);
            if (gap > 0.1 || !standable(level, front)) {
                break;
            }
            last = next;
        }
        return last;
    }

    /** The wall in block column (x, z) for a player whose feet are at {@code feetY}, or null. */
    @Nullable
    private static Column column(Level level, int x, int z, double feetY, Direction normal) {
        int base = Mth.floor(feetY + 0.01);
        double covered = feetY;
        AABB body = null;
        BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
        // base - 1 catches fences and walls, whose shape reaches into the block above.
        for (int by = base - 1; by <= base + 1; by++) {
            pos.set(x, by, z);
            VoxelShape shape = level.getBlockState(pos).getCollisionShape(level, pos);
            if (shape.isEmpty()) {
                continue;
            }
            double bottom = by + shape.min(Direction.Axis.Y);
            double top = by + shape.max(Direction.Axis.Y);
            if (bottom <= covered + 0.1 && top > covered) {
                covered = top;
                if (body == null) {
                    body = shape.bounds().move(x, by, z);
                }
            }
        }
        double height = covered - feetY;
        if (body == null || height < MIN_HEIGHT - 1.0E-6) {
            return null;
        }
        boolean alongX = normal.getAxis() == Direction.Axis.Z;
        Direction.Axis alongAxis = alongX ? Direction.Axis.X : Direction.Axis.Z;
        double min = body.min(alongAxis);
        double max = body.max(alongAxis);
        if (max - min < MIN_WIDTH) {
            return null;
        }
        double face = normal.getAxisDirection() == Direction.AxisDirection.POSITIVE
                ? body.max(normal.getAxis())
                : body.min(normal.getAxis());
        return new Column(x, z, face, min, max, height);
    }

    /** Room for the cover hitbox at {@code pos}, with floor under its centre. */
    private static boolean standable(Level level, Vec3 pos) {
        double height = CoverState.IN_COVER.dimensions().height();
        return level.noCollision(box(pos, HALF_WIDTH, 0.001, height)) && hasFloor(level, pos);
    }

    private static boolean hasFloor(Level level, Vec3 pos) {
        return !level.noCollision(box(pos, 0.05, -STEP_HEIGHT, 0));
    }

    /** Can the low hitbox run straight from {@code from} to {@code to}: no obstacle, no drop. */
    private static boolean clearSegment(Level level, Vec3 from, Vec3 to) {
        double height = CoverState.COVER_DASH.dimensions().height();
        int samples = Math.max(1, Mth.ceil(horizontalDistance(from, to) / 0.2));
        List<Vec3> points = new ArrayList<>(samples);
        for (int i = 1; i <= samples; i++) {
            points.add(from.lerp(to, (double) i / samples));
        }
        for (Vec3 p : points) {
            // Anything up to the step height is walked over automatically.
            if (!level.noCollision(box(p, HALF_WIDTH, STEP_HEIGHT, height))
                    || level.noCollision(box(p, HALF_WIDTH, -STEP_HEIGHT, 0))) {
                return false;
            }
        }
        return true;
    }

    private static AABB box(Vec3 pos, double halfWidth, double fromY, double toY) {
        return new AABB(pos.x - halfWidth, pos.y + fromY, pos.z - halfWidth,
                pos.x + halfWidth, pos.y + toY, pos.z + halfWidth);
    }

    private static double clampTo(Column column, double along) {
        double min = column.min + HALF_WIDTH;
        double max = column.max - HALF_WIDTH;
        return min > max ? (column.min + column.max) / 2 : Mth.clamp(along, min, max);
    }

    private static double horizontalDistance(Vec3 a, Vec3 b) {
        return Math.hypot(a.x - b.x, a.z - b.z);
    }
}
