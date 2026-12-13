package io.github.caioneves214.stealthcover.gametest;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverManager;
import io.github.caioneves214.stealthcover.cover.CoverScanner;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.stealth.StealthMode;
import io.github.caioneves214.stealthcover.stealth.SuspicionTracker;
import io.github.caioneves214.stealthcover.stealth.VisionSensor;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.monster.Zombie;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/**
 * Headless checks of mob perception. A zombie north of the wall (z=2) looks south at a mock
 * player south of it. Each test runs within one tick, so the tick hook doesn't interfere.
 */
@GameTestHolder(StealthCover.MODID)
@PrefixGameTestTemplate(false)
public final class VisionGameTests {
    private static final float NORTH = 180;
    private static final float SOUTH = 0;

    @GameTest(template = "empty")
    public static void lowWallHidesCoverButNotPeek(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 6, 1);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        Player player = player(helper, 5.5, 7.31);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 1, "standing behind a low wall");
        cover(helper, player, CoverState.IN_COVER);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 0, "in cover");
        cover(helper, player, CoverState.PEEKING);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 1, "peeking over the top");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void cornerPeekLeansPastATallWall(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 6, 2);
        // Straight across from the east corner of the wall (x=8).
        Zombie zombie = zombie(helper, 8.45, 2.5, SOUTH);
        Player player = player(helper, 7.7, 7.31);
        cover(helper, player, CoverState.IN_COVER);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 0, "in cover at the corner");
        cover(helper, player, CoverState.PEEKING);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 1, "leaning out");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void visionHasAConeAndARange(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 2, "in the open");
        turn(zombie, NORTH);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 0, "behind the mob");
        turn(zombie, SOUTH);
        player.setPos(player.position().add(0, 0, 40));
        expect(helper, VisionSensor.visiblePoints(zombie, player), 0, "out of range");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void targetOnlyAfterFullDetectionAndForgottenAfterHiding(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        player.setShiftKeyDown(true);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == null, "vanilla targeting must be refused");

        VisionSensor.evaluate(zombie, List.of(player));
        helper.assertTrue(zombie.getTarget() == null, "one glance must not be enough");
        for (int i = 0; i < 10; i++) {
            VisionSensor.evaluate(zombie, List.of(player));
        }
        helper.assertTrue(zombie.getTarget() == player, "full detection must set the target");

        wall(helper, 3, 8, 6, 3);
        VisionSensor.evaluate(zombie, List.of(player));
        helper.assertTrue(zombie.getTarget() == player, "hiding is not forgotten at once");
        for (int i = 0; i < 15; i++) {
            VisionSensor.evaluate(zombie, List.of(player));
        }
        helper.assertTrue(zombie.getTarget() == null, "target must be dropped once suspicion drains");
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == null, "and can't be re-acquired unseen");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void attackingGivesThePlayerAway(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        player.setShiftKeyDown(true);
        Zombie zombie = zombie(helper, 5.5, 2.5, NORTH);
        zombie.hurt(helper.getLevel().damageSources().playerAttack(player), 1);
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == player, "the attacker must be targetable");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void outsideStealthTargetingIsVanilla(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        Zombie zombie = zombie(helper, 5.5, 2.5, NORTH);
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == player, "vanilla targeting must be accepted");
        evaluate(zombie, player, 20);
        helper.assertTrue(zombie.getTarget() == player, "the sensor must leave the target alone");
        helper.assertTrue(suspicion(zombie, player) == null, "and keep no suspicion");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void enteringStealthKeepsTheChase(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        zombie.setTarget(player);
        player.setShiftKeyDown(true);
        evaluate(zombie, player, 1);
        expectEngaged(helper, zombie, player);

        wall(helper, 3, 8, 6, 3);
        evaluate(zombie, player, 15);
        helper.assertTrue(zombie.getTarget() == null, "hiding must end the chase");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void enteringStealthUnseenStillStartsEngaged(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        zombie.setTarget(player);
        wall(helper, 3, 8, 6, 3);
        player.setShiftKeyDown(true);
        expect(helper, VisionSensor.visiblePoints(zombie, player), 0, "behind the wall");
        evaluate(zombie, player, 1);
        expectEngaged(helper, zombie, player);

        evaluate(zombie, player, 15);
        helper.assertTrue(zombie.getTarget() == null, "staying hidden must end the chase");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void leavingStealthHandsOverToVanilla(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        player.setShiftKeyDown(true);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        evaluate(zombie, player, 1);
        helper.assertTrue(suspicion(zombie, player) != null, "a glance must raise suspicion");
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == null, "but not allow the target yet");

        player.setShiftKeyDown(false);
        evaluate(zombie, player, 1);
        helper.assertTrue(suspicion(zombie, player) == null, "leaving stealth must clear the suspicion");
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == player, "and free vanilla targeting");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void leavingStealthDropsASensorTarget(GameTestHelper helper) {
        floor(helper);
        Player player = player(helper, 5.5, 8.5);
        player.setShiftKeyDown(true);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        evaluate(zombie, player, 11);
        expectEngaged(helper, zombie, player);

        // No target goal is running on this zombie, so nothing else would ever drop the target.
        player.setShiftKeyDown(false);
        evaluate(zombie, player, 1);
        helper.assertTrue(zombie.getTarget() == null, "a target only the sensor set must be dropped");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void coverCountsAsStealth(GameTestHelper helper) {
        floor(helper);
        wall(helper, 4, 7, 6, 1);
        Player player = player(helper, 5.5, 7.31);
        Zombie zombie = zombie(helper, 5.5, 2.5, SOUTH);
        helper.assertFalse(StealthMode.active(player), "standing is not stealth");
        cover(helper, player, CoverState.IN_COVER);
        helper.assertTrue(StealthMode.active(player), "cover is stealth without Shift");
        zombie.setTarget(player);
        helper.assertTrue(zombie.getTarget() == null, "an undetected player in cover can't be targeted");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void ratesFollowExposureLightAndSpeed(GameTestHelper helper) {
        float dark = SuspicionTracker.ratePerTick(1, 0, 0.1, 3);
        float lit = SuspicionTracker.ratePerTick(1, 15, 0.1, 3);
        helper.assertTrue(SuspicionTracker.ratePerTick(0, 15, 0.3, 3) < 0, "unseen must decay");
        helper.assertTrue(Math.abs(dark - lit * 0.3F) < 1.0E-6F, "darkness slows the glimpse");
        helper.assertTrue(SuspicionTracker.ratePerTick(2, 0, 0.1, 3) > lit, "two points are faster");
        helper.assertTrue(SuspicionTracker.ratePerTick(1, 15, 0.3, 3) > lit, "running stands out");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void distanceSlowsNoticing(GameTestHelper helper) {
        float close = SuspicionTracker.ratePerTick(2, 15, 0.1, 4);
        helper.assertTrue(SuspicionTracker.ratePerTick(2, 15, 0.1, 1) == close, "nothing is faster than 4 blocks");
        helper.assertTrue(Math.abs(SuspicionTracker.ratePerTick(2, 15, 0.1, 8) - close / 2) < 1.0E-6F, "8 blocks take twice as long");
        helper.assertTrue(Math.abs(SuspicionTracker.ratePerTick(2, 15, 0.1, 24) - close / 6) < 1.0E-6F, "24 blocks take six times as long");
        helper.assertTrue(SuspicionTracker.ratePerTick(0, 15, 0.1, 24) == SuspicionTracker.ratePerTick(0, 15, 0.1, 1),
                "forgetting does not depend on distance");
        helper.succeed();
    }

    private static void floor(GameTestHelper helper) {
        for (int x = 0; x < 16; x++) {
            for (int z = 0; z < 16; z++) {
                helper.setBlock(new BlockPos(x, 1, z), Blocks.STONE);
            }
        }
    }

    private static void wall(GameTestHelper helper, int x0, int x1, int z, int height) {
        for (int x = x0; x <= x1; x++) {
            for (int y = 0; y < height; y++) {
                helper.setBlock(new BlockPos(x, 2 + y, z), Blocks.STONE);
            }
        }
    }

    private static Vec3 at(GameTestHelper helper, double x, double z) {
        return Vec3.atLowerCornerOf(helper.absolutePos(BlockPos.ZERO)).add(x, 2, z);
    }

    private static Zombie zombie(GameTestHelper helper, double x, double z, float yaw) {
        Zombie zombie = helper.spawnWithNoFreeWill(EntityType.ZOMBIE, new Vec3(x, 2, z));
        zombie.setBaby(false);
        zombie.setPos(at(helper, x, z));
        turn(zombie, yaw);
        return zombie;
    }

    private static void turn(Zombie zombie, float yaw) {
        zombie.setYRot(yaw);
        zombie.setYHeadRot(yaw);
        zombie.setXRot(0);
    }

    private static Player player(GameTestHelper helper, double x, double z) {
        Player player = helper.makeMockPlayer(GameType.SURVIVAL);
        player.setPos(at(helper, x, z));
        return player;
    }

    /** Stands in for CoverManager, which only handles server players: scan, store, resize. */
    private static void cover(GameTestHelper helper, Player player, CoverState state) {
        CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), player.position(), NORTH);
        helper.assertTrue(spot != null, "no cover next to the player");
        int corner = spot.low() ? 0 : spot.track().cornerAt(player.position(), NORTH, CoverManager.EDGE_TOLERANCE);
        ModAttachments.cover(player).applySync(state, spot.normal(), spot.low(), spot.track(), List.of(), corner);
        player.refreshDimensions();
    }

    private static void evaluate(Zombie zombie, Player player, int times) {
        for (int i = 0; i < times; i++) {
            VisionSensor.evaluate(zombie, List.of(player));
        }
    }

    private static SuspicionTracker.Entry suspicion(Zombie zombie, Player player) {
        return zombie.getData(ModAttachments.SUSPICION).get(player.getUUID());
    }

    private static void expectEngaged(GameTestHelper helper, Zombie zombie, Player player) {
        SuspicionTracker.Entry entry = suspicion(zombie, player);
        helper.assertTrue(entry != null && entry.engaged(), "the mob must be engaged");
        helper.assertTrue(zombie.getTarget() == player, "and keep its target");
    }

    private static void expect(GameTestHelper helper, int actual, int expected, String what) {
        helper.assertTrue(actual == expected, what + ": " + actual + " visible points, expected " + expected);
    }
}
