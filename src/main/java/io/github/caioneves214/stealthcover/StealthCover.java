package io.github.caioneves214.stealthcover;

import com.mojang.logging.LogUtils;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import org.slf4j.Logger;

/**
 * Common (client + dedicated server) entry point.
 * Server-authoritative systems (cover state, hitbox, mob perception) are registered from here.
 */
@Mod(StealthCover.MODID)
public final class StealthCover {
    public static final String MODID = "stealthcover";
    public static final Logger LOGGER = LogUtils.getLogger();

    public StealthCover(IEventBus modEventBus, ModContainer modContainer) {
        LOGGER.info("Stealth & Cover loading");
    }
}
