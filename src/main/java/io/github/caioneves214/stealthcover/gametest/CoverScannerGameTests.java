package io.github.caioneves214.stealthcover.gametest;

import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverManager;
import io.github.caioneves214.stealthcover.cover.CoverMovementHandler;
import io.github.caioneves214.stealthcover.cover.CoverScanner;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.CoverTrack;
import io.github.caioneves214.stealthcover.network.CoverStateSyncPayload;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.util.List;
import java.util.Optional;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/**
 * Headless checks of the cover geometry ({@code ./gradlew runGameTestServer}).
 * Floor at relative y=1, feet at y=2. Yaw 180 looks north (-z).
 */
@GameTestHolder(StealthCover.MODID)
@PrefixGameTestTemplate(false)
public final class CoverScannerGameTests {
    private static final float NORTH = 180;

    @GameTest(template = "empty")
    public static void lowWallIsFoundWithEdgeLock(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 6, 1, Blocks.STONE);
        Vec3 origin = origin(helper);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 8.5), NORTH);
        helper.assertTrue(spot != null, "no cover found");
        helper.assertTrue(spot.normal() == Direction.SOUTH, "normal " + spot.normal());
        helper.assertTrue(spot.low(), "1 block wall must be low cover");
        close(helper, spot.track().min() - origin.x, 4.3, "min");
        close(helper, spot.track().max() - origin.x, 7.7, "max");
        close(helper, spot.stand().z - origin.z, 7.31, "stand z");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void tallWallIsNotLow(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 6, 2, Blocks.STONE);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 8.5), NORTH);
        helper.assertTrue(spot != null && !spot.low(), "2 block wall must be tall cover");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void slabAndDistantWallAreIgnored(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 8, 1, Blocks.STONE_SLAB);
        wall(helper, 4, 7, 2, 1, Blocks.STONE);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 10.5), NORTH);
        helper.assertTrue(spot == null, "slab or wall beyond 3.5 blocks was picked: " + spot);
        helper.succeed();
    }

    /** A closer wall at the player's back must not win over the one they are looking at. */
    @GameTest(template = "empty")
    public static void wallInFrontWinsOverACloserOneBehind(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 5, 1, Blocks.STONE); // in front, face at z=6, 2.7 blocks away
        wall(helper, 4, 7, 10, 1, Blocks.STONE); // behind, face at z=10, 0.7 blocks away
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 9.0), NORTH);
        helper.assertTrue(spot != null, "no cover found");
        helper.assertTrue(spot.normal() == Direction.SOUTH, "went to the wall behind: normal " + spot.normal());
        helper.succeed();
    }

    /** With only a wall behind, out of arm's reach, nothing is chosen; at arm's reach it still is. */
    @GameTest(template = "empty")
    public static void wallBehindOnlyCountsWhenAlreadyAtIt(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 10, 1, Blocks.STONE); // face at z=10
        CoverScanner.Spot far = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 7.5), NORTH);
        helper.assertTrue(far == null, "picked a wall 2.5 blocks behind: " + far);
        CoverScanner.Spot near = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 9.0), NORTH);
        helper.assertTrue(near != null && near.normal() == Direction.NORTH, "wall at the back not found: " + near);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void fenceUsesItsRealShape(GameTestHelper helper) {
        floor(helper);
        for (int x = 4; x <= 7; x++) {
            BlockPos pos = new BlockPos(x, 2, 6);
            helper.setBlock(pos, Block.updateFromNeighbourShapes(Blocks.OAK_FENCE.defaultBlockState(),
                    helper.getLevel(), helper.absolutePos(pos)));
        }
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 8.5), NORTH);
        helper.assertTrue(spot != null, "no cover found");
        helper.assertTrue(!spot.low(), "a 1.5 high fence can't be peeked over");
        // The fence face is inset at 0.625 of its block, not at the block boundary.
        close(helper, spot.stand().z - origin(helper).z, 6.625 + 0.31, "stand z");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void ledgeLocksTheStrafe(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 9, 6, 1, Blocks.STONE);
        helper.setBlock(new BlockPos(8, 1, 7), Blocks.AIR);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 8.5), NORTH);
        helper.assertTrue(spot != null, "no cover found");
        close(helper, spot.track().max() - origin(helper).x, 7.7, "max stops before the hole");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void strafeStopsAtTheCorner(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 6, 1, Blocks.STONE);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 5.5, 8.5), NORTH);
        Vec3 pos = spot.stand();
        // Facing the wall, holding D (right strafe = negative left impulse) goes east.
        for (int i = 0; i < 100; i++) {
            pos = pos.add(CoverMovementHandler.strafe(spot.track(), pos, -1, 0, NORTH));
        }
        close(helper, pos.x, spot.track().max(), "stops at the east corner");
        close(helper, pos.z, spot.track().line(), "stays against the wall");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void dashGoesAroundTheCurrentWall(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 9, 1, Blocks.STONE);
        wall(helper, 7, 10, 5, 1, Blocks.STONE);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, 7.5, 11.5), NORTH);
        helper.assertTrue(spot != null, "no first cover");
        Vec3 corner = spot.track().vec(spot.track().max(), spot.stand().y, spot.track().line());
        // Aim north-east, across the current wall.
        CoverScanner.Dash dash = CoverScanner.findDash(helper.getLevel(), corner, -165, spot.track(), spot.normal());
        helper.assertTrue(dash != null, "no dash target");
        helper.assertTrue(dash.path().size() > 1, "path must go around the wall: " + dash.path());
        close(helper, dash.spot().stand().z - origin(helper).z, 6.31, "arrives behind the second wall");
        helper.succeed();
    }

    /** The step out of a corner goes to the same point on both ends, and back, at a steady pace. */
    @GameTest(template = "empty")
    public static void cornerPeekStepsOutAndBack(GameTestHelper helper) {
        CoverTrack track = tallWall(helper, 5, 8).track();
        double x = origin(helper).x;
        close(helper, track.leanAlong(-1) - x, 4.85, "lean out of the west corner");
        close(helper, track.leanAlong(1) - x, 9.15, "lean out of the east corner");
        for (int side : new int[] {-1, 1}) {
            Vec3 end = track.vec(side < 0 ? track.min() : track.max(), track.y(), track.line());
            Vec3 pos = end;
            for (int i = 0; i < 6; i++) {
                pos = pos.add(CoverMovementHandler.stepOut(track, pos, side));
            }
            close(helper, track.along(pos), track.leanAlong(side), "stepped out, side " + side);
            helper.assertTrue(track.closest(pos, side).distanceTo(pos) < 1.0E-6, "the step out must not count as drift");
            helper.assertTrue(track.closest(pos, 0).distanceTo(pos) > 0.4, "without a peek it is drift");
            // The wall checks use the column at the end of the track: outside the corner there is no wall.
            helper.assertTrue(CoverScanner.lowCoverAt(helper.getLevel(), track, Direction.SOUTH, pos) == null, "wall outside");
            helper.assertTrue(Boolean.FALSE.equals(CoverScanner.lowCoverAt(helper.getLevel(), track, Direction.SOUTH,
                    track.closest(pos))), "the wall at the end of the track must still be read");
            for (int i = 0; i < 6; i++) {
                Vec3 step = CoverMovementHandler.strafe(track, pos, 0, 0, NORTH);
                helper.assertTrue(step.length() < 0.1, "jumped back: " + step.length());
                pos = pos.add(step);
            }
            close(helper, pos.distanceTo(end), 0, "back on the track, side " + side);
        }
        helper.succeed();
    }

    /** On a wall one block wide the player is at both corners: the view chooses, or the nearest one. */
    @GameTest(template = "empty")
    public static void pillarCornerFollowsTheView(GameTestHelper helper) {
        CoverTrack track = tallWall(helper, 6, 6).track();
        Vec3 pos = at(helper, 6.45, 7.31);
        double tolerance = CoverManager.EDGE_TOLERANCE;
        corner(helper, track.cornerAt(pos, NORTH + 40, tolerance), 1, "looking north-east");
        corner(helper, track.cornerAt(pos, NORTH - 40, tolerance), -1, "looking north-west");
        corner(helper, track.cornerAt(pos, NORTH, tolerance), -1, "looking straight, nearer the west corner");
        corner(helper, track.cornerAt(pos.add(0.1, 0, 0), NORTH, tolerance), 1, "looking straight, nearer the east corner");
        Vec3 eastEnd = track.vec(track.max(), track.y(), track.line());
        corner(helper, track.cornerAt(eastEnd, NORTH - 40, tolerance), -1, "back from the east corner, looking north-west");
        helper.assertTrue(CoverScanner.canStepOut(helper.getLevel(), track, eastEnd, -1), "across the pillar refused");
        CoverTrack wall = tallWall(helper, 4, 9).track();
        corner(helper, wall.cornerAt(at(helper, 7, 7.31), NORTH + 40, tolerance), 0, "away from the corners");
        corner(helper, wall.cornerAt(at(helper, 4.4, 7.31), NORTH + 40, tolerance), -1, "at the west corner, whatever the view");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void steppingOutNeedsRoomAndFloor(GameTestHelper helper) {
        CoverTrack track = tallWall(helper, 5, 8).track();
        Vec3 west = track.vec(track.min(), track.y(), track.line());
        Vec3 east = track.vec(track.max(), track.y(), track.line());
        helper.assertTrue(CoverScanner.canStepOut(helper.getLevel(), track, west, -1), "free corner refused (west)");
        helper.assertTrue(CoverScanner.canStepOut(helper.getLevel(), track, east, 1), "free corner refused (east)");
        // An inner corner: a block beside the player. At head height it is enough too.
        helper.setBlock(new BlockPos(4, 3, 7), Blocks.STONE);
        helper.assertTrue(!CoverScanner.canStepOut(helper.getLevel(), track, west, -1), "stepped into a block");
        helper.setBlock(new BlockPos(9, 1, 7), Blocks.AIR);
        helper.assertTrue(!CoverScanner.canStepOut(helper.getLevel(), track, east, 1), "stepped over a hole");
        helper.succeed();
    }

    /** The payload is written field by field: what goes in must come out. */
    @GameTest(template = "empty")
    public static void coverStateSurvivesTheNetwork(GameTestHelper helper) {
        CoverTrack track = tallWall(helper, 5, 8).track();
        for (int side = -1; side <= 1; side++) {
            CoverStateSyncPayload sent = new CoverStateSyncPayload(1234, CoverState.PEEKING, Optional.of(Direction.SOUTH),
                    side == 0, Optional.of(track), List.of(new Vec3(1.5, 2, -3)), side);
            ByteBuf buffer = Unpooled.buffer();
            CoverStateSyncPayload.STREAM_CODEC.encode(buffer, sent);
            CoverStateSyncPayload read = CoverStateSyncPayload.STREAM_CODEC.decode(buffer);
            helper.assertTrue(sent.equals(read) && buffer.readableBytes() == 0, sent + " became " + read);
        }
        helper.succeed();
    }

    /** A two-block wall along x at z=6 with the floor under it, as cover taken from the south. */
    private static CoverScanner.Spot tallWall(GameTestHelper helper, int x0, int x1) {
        floor(helper);
        wall(helper, x0, x1, 6, 2, Blocks.STONE);
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), at(helper, (x0 + x1 + 1) / 2.0, 8.5), NORTH);
        helper.assertTrue(spot != null && !spot.low(), "tall cover not found: " + spot);
        return spot;
    }

    private static void corner(GameTestHelper helper, int actual, int expected, String what) {
        helper.assertTrue(actual == expected, what + ": corner " + actual + ", expected " + expected);
    }

    private static void floor(GameTestHelper helper) {
        for (int x = 0; x < 16; x++) {
            for (int z = 0; z < 16; z++) {
                helper.setBlock(new BlockPos(x, 1, z), Blocks.STONE);
            }
        }
    }

    /** A wall along x, from x0 to x1 inclusive. */
    private static void wall(GameTestHelper helper, int x0, int x1, int z, int height, Block block) {
        for (int x = x0; x <= x1; x++) {
            for (int y = 0; y < height; y++) {
                helper.setBlock(new BlockPos(x, 2 + y, z), block);
            }
        }
    }

    private static Vec3 origin(GameTestHelper helper) {
        return Vec3.atLowerCornerOf(helper.absolutePos(BlockPos.ZERO));
    }

    private static Vec3 at(GameTestHelper helper, double x, double z) {
        return origin(helper).add(x, 2, z);
    }

    private static void close(GameTestHelper helper, double actual, double expected, String what) {
        helper.assertTrue(Math.abs(actual - expected) < 0.02, what + ": " + actual + " != " + expected);
    }
}
