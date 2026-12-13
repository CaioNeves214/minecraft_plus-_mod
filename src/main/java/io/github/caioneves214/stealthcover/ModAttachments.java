package io.github.caioneves214.stealthcover;

import io.github.caioneves214.stealthcover.cover.CoverState;
import io.github.caioneves214.stealthcover.cover.PlayerCoverData;
import io.github.caioneves214.stealthcover.stealth.SuspicionTracker;
import java.util.function.Supplier;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.attachment.AttachmentType;
import net.neoforged.neoforge.registries.DeferredRegister;
import net.neoforged.neoforge.registries.NeoForgeRegistries;

public final class ModAttachments {
    private static final DeferredRegister<AttachmentType<?>> ATTACHMENT_TYPES =
            DeferredRegister.create(NeoForgeRegistries.Keys.ATTACHMENT_TYPES, StealthCover.MODID);

    /** No serializer on purpose: cover state is transient (never saved, not copied on death). */
    public static final Supplier<AttachmentType<PlayerCoverData>> COVER =
            ATTACHMENT_TYPES.register("cover", () -> AttachmentType.builder(PlayerCoverData::new).build());

    /** On perceptive mobs: what each one knows about each player. Transient like {@link #COVER}. */
    public static final Supplier<AttachmentType<SuspicionTracker>> SUSPICION =
            ATTACHMENT_TYPES.register("suspicion", () -> AttachmentType.builder(SuspicionTracker::new).build());

    /** On server players: game time until which they count as in stealth (see StealthMode). Transient too. */
    public static final Supplier<AttachmentType<Long>> STEALTH_UNTIL =
            ATTACHMENT_TYPES.register("stealth_until", () -> AttachmentType.builder(() -> Long.MIN_VALUE).build());

    private ModAttachments() {}

    static void register(IEventBus modEventBus) {
        ATTACHMENT_TYPES.register(modEventBus);
    }

    /** Cover data of a player, created on first access (state NONE). */
    public static PlayerCoverData cover(Player player) {
        return player.getData(COVER);
    }

    /** Current state without creating the attachment for players that never used cover. */
    public static CoverState stateOf(Player player) {
        return player.hasData(COVER)
                ? player.getData(COVER).state()
                : CoverState.NONE;
    }
}
