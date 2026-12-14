# Test lab and profiling (Etapa 5)

Package `lab/`, **development only**: it runs from the class folder (`runClient`, `runGameTestServer`) and the `jar` task
leaves it out, like `gametest/`. No production class refers to it.

## Commands (op 2)

| Command | What it does |
| :--- | :--- |
| `/stealthcover lab build` | Builds (or rebuilds) the lab with 5 mobs and goes there |
| `/stealthcover lab go <station>` | Stands in front of a station, looking at it |
| `/stealthcover lab mobs <0-200>` | Replaces the lab mobs |
| `/stealthcover lab profile [seconds]` | Tick time and the mod's share of it (10 s by default) |
| `/stealthcover lab hitbox` | Starts comparing the client's hitbox with the server's; again for the result |
| `/stealthcover lab clear` | Removes blocks and mobs |

The lab is always at 200, 200, 0 of the overworld of any world: a flat platform closed by glass. `LabStation` has the
shapes and what the scanner must make of each: `low`, `tall`, `corner` (an L), `dash` (two staggered low walls), `slab`
(too low, no cover), `slab_top` (1.5 high, tall), `stairs` (low), `fence` (tall). Walls are used from the south, and the
mobs start north of them looking south. The mobs are not reloaded from disk: after reopening the world, use
`lab mobs 5`. No creepers on purpose, they blow the floor away. The commands don't touch the game rules; for clean
numbers use `/gamerule doMobSpawning false`.

## How it measures

- **`profile`** (`LabProfiler`): the tick is timed from `ServerTickEvent.Pre` to `Post`. The mod's share is timed from
  outside, between a HIGHEST and a LOWEST listener of `EntityTickEvent.Post` and `PlayerTickEvent.Post`, where its
  per-tick work hangs, so the production code has no timers. Upper bound: it includes other listeners and the timer.
  Not included: work done on a packet (the scan on V) and the target-change event. Check "in stealth N% of the time" in
  the report: hits push the player out of cover, and outside stealth the sensor does nothing.
- **`hitbox`** (`LabHitboxWatch`, singleplayer only): every client tick, compares state, width, height and eye height with
  the server player of the same process. It counts all changes seen, the late ones, and logs a warning if a difference
  lasts 5 ticks. A client with a throttled frame rate (hidden window with vsync) samples in bursts and misses changes.

## Results (2026-12-13, Ryzen 5 5600G, integrated server, 300 ticks per row)

| Scene | MSPT avg / p95 | Mod avg / p95 per tick |
| :--- | :--- | :--- |
| No lab mobs, outside stealth | 1.91 / 3.05 ms | 0.016 / 0.029 ms |
| 5 mobs, outside stealth | 2.21 / 3.20 ms | 0.014 / 0.019 ms |
| 5 mobs, in cover | 2.04 / 2.81 ms | 0.069 / 0.143 ms |
| 100 mobs, outside stealth | 3.88 / 5.13 ms | 0.030 / 0.041 ms |
| 100 mobs, in cover | 4.12 / 5.80 ms | 0.128 / 0.211 ms |

The worst case is 0.26% of the 50 ms tick budget. Two natural mobs of the tag were also loaded in every scene.

Hitbox: 40 forced changes through every state, none late; with the keys (entry, peek at a low wall and at a corner,
cover-to-cover dash, jump out) only leaving cover was late, by 1 tick. `F3+T` while in cover keeps the pose.

## Tests

`gametest/LabGameTests`: every station is read by `CoverScanner` as declared, and every `CoverState` sets its hitbox.
