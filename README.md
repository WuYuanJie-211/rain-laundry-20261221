# Two Seconds Late

[![make.fun · u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/WuYuanJie-211/rain-laundry-20261221/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/WuYuanJie-211/rain-laundry-20261221/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)

One flat-color frame: a smug cloud hangs over a fresh washing line, a single
fat raindrop has just let go above the white sheet, and the owner is frozen
mid-hang, peg still in hand. The two seconds before sadness.

v2 redraws the scene for thumbnail judging: blazing blue sky with a small
sun so the dark slate cloud reads as a sniper, a bigger cyan drop hanging
just above the sheet with its shadow already waiting on the cloth, and a
warm-lit owner in 3/4 profile pinning the sheet's corner with an oversized
peg. Basket and trousers are gone; every remaining shape carries the story.

v3 polish: speed streaks removed and the drop smoothed into one teardrop,
towel shortened for sky clearance over the owner's head, mouth redrawn as a
dark gritted-teeth grimace, brows dropped onto the forehead skin, neck and
shoulders sealed smooth, ground shadow removed, cloud's right edge puffed
round — every fix aimed at the 128px thumbnail read.

## How it works

`main.py` is pure Python standard library. It draws the scene with scanline
primitives (rects, ellipses, polygons, thick lines) on a 2x supersampled
canvas, downsamples for clean edges, and writes `/output/entry.png`
(1024x1024) with a hand-rolled PNG encoder. No randomness, no clock, no
network: every run produces the identical image. The cyan of the single
raindrop appears nowhere else in the palette, so the drop stays the focal
point even at thumbnail size.
