package io.github.caioneves214.stealthcover.lab;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/**
 * One cover shape of the lab. Walls run along +x from {@code base} (feet level) and are used from the south, looking
 * north. The GameTests check that the scanner reads each one as {@link #expected}.
 */
public enum LabStation {
    LOW(Cover.LOW) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 5, 1, Blocks.STONE_BRICKS.defaultBlockState());
        }
    },
    TALL(Cover.TALL) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 5, 2, Blocks.STONE_BRICKS.defaultBlockState());
        }
    },
    /** An L: inner corner at the west end, outer corner at the east one. */
    CORNER(Cover.TALL) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            BlockState bricks = Blocks.STONE_BRICKS.defaultBlockState();
            wall(level, base, 5, 2, bricks);
            for (int z = 1; z <= 3; z++) {
                wall(level, base.south(z), 1, 2, bricks);
            }
        }
    },
    /** Two staggered low walls, for the cover-to-cover dash. */
    DASH(Cover.LOW) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 4, 1, Blocks.STONE_BRICKS.defaultBlockState());
            wall(level, base.offset(3, 0, -4), 4, 1, Blocks.STONE_BRICKS.defaultBlockState());
        }
    },
    /** Half a block: too low to hide behind. */
    SLAB(Cover.NONE) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 5, 1, Blocks.STONE_BRICK_SLAB.defaultBlockState());
        }
    },
    /** A block with a slab on top: 1.5 high, above the peek eye. */
    SLAB_TOP(Cover.TALL) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 5, 1, Blocks.STONE_BRICKS.defaultBlockState());
            wall(level, base.above(), 5, 1, Blocks.STONE_BRICK_SLAB.defaultBlockState());
        }
    },
    /** Full side to the south, towards the player. */
    STAIRS(Cover.LOW) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 5, 1, Blocks.STONE_BRICK_STAIRS.defaultBlockState()
                    .setValue(StairBlock.FACING, Direction.SOUTH));
        }
    },
    FENCE(Cover.TALL) {
        @Override
        void build(ServerLevel level, BlockPos base) {
            wall(level, base, 5, 1, Blocks.OAK_FENCE.defaultBlockState());
        }
    };

    /** What the scanner must make of a station. */
    public enum Cover { NONE, LOW, TALL }

    public final Cover expected;

    LabStation(Cover expected) {
        this.expected = expected;
    }

    abstract void build(ServerLevel level, BlockPos base);

    public final void place(ServerLevel level, BlockPos base) {
        build(level, base);
    }

    /** Where the player starts: in front of the wall, two blocks from it, to be turned north. */
    public static Vec3 start(BlockPos base) {
        return new Vec3(base.getX() + 2.5, base.getY(), base.getZ() + 3);
    }

    private static void wall(ServerLevel level, BlockPos base, int length, int height, BlockState state) {
        for (int x = 0; x < length; x++) {
            for (int y = 0; y < height; y++) {
                BlockPos pos = base.offset(x, y, 0);
                level.setBlockAndUpdate(pos, Block.updateFromNeighbourShapes(state, level, pos)); // fences connect
            }
        }
    }
}
