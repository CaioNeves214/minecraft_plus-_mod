package io.github.caioneves214.stealthcover.gametest;

import io.github.caioneves214.stealthcover.ModAttachments;
import io.github.caioneves214.stealthcover.StealthCover;
import io.github.caioneves214.stealthcover.cover.CoverScanner;
import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.lab.LabStation;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.entity.EntityDimensions;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/** The lab stations are what they claim to be, and every cover state has its hitbox. */
@GameTestHolder(StealthCover.MODID)
@PrefixGameTestTemplate(false)
public final class LabGameTests {
    private static final float NORTH = 180;

    @GameTest(template = "empty")
    public static void everyStationIsReadAsExpected(GameTestHelper helper) {
        for (LabStation station : LabStation.values()) {
            for (BlockPos pos : BlockPos.betweenClosed(0, 1, 0, 15, 4, 15)) {
                helper.setBlock(pos, pos.getY() == 1 ? Blocks.STONE : Blocks.AIR);
            }
            BlockPos base = helper.absolutePos(new BlockPos(4, 2, 8));
            station.place(helper.getLevel(), base);
            CoverScanner.Spot spot = CoverScanner.findNearest(helper.getLevel(), LabStation.start(base), NORTH);
            LabStation.Cover read = spot == null ? LabStation.Cover.NONE
                    : spot.low() ? LabStation.Cover.LOW : LabStation.Cover.TALL;
            helper.assertTrue(read == station.expected, station + " read as " + read + ": " + spot);
            helper.assertTrue(spot == null || spot.normal() == Direction.SOUTH, station + " faces " + spot);
            if (station == LabStation.DASH) {
                CoverScanner.Dash dash = CoverScanner.findDash(helper.getLevel(), spot.stand(), -150, spot.track(), spot.normal());
                helper.assertTrue(dash != null, "the second wall can't be reached");
            }
        }
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void everyStateSetsItsHitbox(GameTestHelper helper) {
        Player player = helper.makeMockPlayer(GameType.SURVIVAL);
        EntityDimensions vanilla = player.getDimensions(player.getPose());
        for (CoverState state : CoverState.values()) {
            ModAttachments.cover(player).applySync(state, Direction.SOUTH, true, null, List.of(), 0);
            player.refreshDimensions();
            EntityDimensions expected = state.dimensions() == null ? vanilla : state.dimensions();
            helper.assertTrue(player.getBbWidth() == expected.width() && player.getBbHeight() == expected.height()
                    && player.getEyeHeight() == expected.eyeHeight()
                    && Math.abs(player.getBoundingBox().getYsize() - expected.height()) < 1.0E-5,
                    state + ": " + player.getBoundingBox() + ", eye " + player.getEyeHeight());
        }
        helper.succeed();
    }
}
