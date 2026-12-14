package io.github.caioneves214.stealthcover.lab;

import io.github.caioneves214.stealthcover.StealthCover;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.component.DataComponents;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.MobSpawnType;
import net.minecraft.world.entity.monster.Zombie;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.component.Unbreakable;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.EntityJoinLevelEvent;

/**
 * Test lab (development only, left out of the jar): a closed flat platform in the sky with one {@link LabStation} of
 * each kind and a few perceptive mobs north of them, looking south. Always at the same place, so a rebuild replaces it.
 */
@EventBusSubscriber(modid = StealthCover.MODID)
final class Lab {
    private static final String MOB_TAG = "stealthcover_lab";
    /** North-west corner of the floor. Stations and mobs stand one block higher. */
    private static final BlockPos ORIGIN = new BlockPos(200, 200, 0);
    private static final int COLUMNS = 4;
    private static final int PITCH_X = 9;
    private static final int PITCH_Z = 14;
    private static final int FIRST_Z = 10;
    private static final int WIDTH = COLUMNS * PITCH_X + 4;
    private static final int DEPTH = 2 * PITCH_Z + 8;
    private static final int FENCE_HEIGHT = 4;
    /** All in the perception tag. No creepers: they blow the floor away. */
    private static final List<EntityType<? extends Mob>> MOBS = List.of(EntityType.ZOMBIE, EntityType.SKELETON,
            EntityType.HUSK, EntityType.PILLAGER, EntityType.VINDICATOR);

    private Lab() {}

    static void build(ServerLevel level) {
        clear(level);
        BlockState floor = Blocks.SMOOTH_STONE.defaultBlockState();
        BlockState glass = Blocks.GLASS.defaultBlockState();
        for (int x = 0; x < WIDTH; x++) {
            for (int z = 0; z < DEPTH; z++) {
                level.setBlockAndUpdate(ORIGIN.offset(x, 0, z), floor);
                if (x == 0 || z == 0 || x == WIDTH - 1 || z == DEPTH - 1) {
                    for (int y = 1; y <= FENCE_HEIGHT; y++) {
                        level.setBlockAndUpdate(ORIGIN.offset(x, y, z), glass);
                    }
                }
            }
        }
        for (LabStation station : LabStation.values()) {
            station.place(level, base(station));
        }
    }

    static void clear(ServerLevel level) {
        removeMobs(level);
        for (BlockPos pos : BlockPos.betweenClosed(ORIGIN, ORIGIN.offset(WIDTH - 1, FENCE_HEIGHT, DEPTH - 1))) {
            if (!level.getBlockState(pos).isAir()) {
                level.setBlockAndUpdate(pos, Blocks.AIR.defaultBlockState());
            }
        }
    }

    static void go(ServerPlayer player, ServerLevel level, LabStation station) {
        Vec3 start = LabStation.start(base(station));
        player.teleportTo(level, start.x, start.y, start.z, 180, 0);
    }

    /** Replaces the lab mobs by {@code count} new ones, in rows north of the stations. */
    static int spawnMobs(ServerLevel level, int count) {
        removeMobs(level);
        int spawned = 0;
        for (int i = 0; i < count; i++) {
            int station = i % LabStation.values().length;
            int round = i / LabStation.values().length;
            BlockPos pos = base(LabStation.values()[station]).offset(round % 6, 0, -6 - round / 6 % 3);
            Mob mob = MOBS.get(i % MOBS.size()).spawn(level, pos, MobSpawnType.COMMAND);
            if (mob == null) {
                continue; // peaceful
            }
            mob.addTag(MOB_TAG);
            mob.setPersistenceRequired();
            mob.setYRot(0);
            mob.setYHeadRot(0);
            if (mob instanceof Zombie zombie) {
                zombie.setBaby(false);
            }
            // Against the sun; unbreakable, or it would wear out.
            ItemStack helmet = new ItemStack(Items.IRON_HELMET);
            helmet.set(DataComponents.UNBREAKABLE, new Unbreakable(false));
            mob.setItemSlot(EquipmentSlot.HEAD, helmet);
            spawned++;
        }
        return spawned;
    }

    private static void removeMobs(ServerLevel level) {
        AABB area = AABB.encapsulatingFullBlocks(ORIGIN, ORIGIN.offset(WIDTH, FENCE_HEIGHT, DEPTH)).inflate(32);
        level.getEntitiesOfClass(Mob.class, area, mob -> mob.getTags().contains(MOB_TAG)).forEach(Mob::discard);
    }

    /** Lab mobs don't come back from disk: their chunk may load after a rebuild, which would double them. */
    @SubscribeEvent
    static void onJoin(EntityJoinLevelEvent event) {
        if (event.loadedFromDisk() && event.getEntity().getTags().contains(MOB_TAG)) {
            event.setCanceled(true);
        }
    }

    private static BlockPos base(LabStation station) {
        int column = station.ordinal() % COLUMNS;
        int row = station.ordinal() / COLUMNS;
        return ORIGIN.offset(3 + column * PITCH_X, 1, FIRST_Z + row * PITCH_Z);
    }
}
