# Two player configurations on the same arrival schedule

At equal bitrate, the 10 ms configuration had about 7 ms less estimated fill at both fixed output sizes. It also had more missing PCM and discarded samples on both passes at each size. Changing packet duration changed the effective controller thresholds and smoothing rate. The [fixed-budget simulation](FIXED_BUDGET.md) examines a simpler policy on four recordings. The earlier [live comparison](DURATION.md) had different active track sizes. This experiment shows that unequal track sizes alone cannot explain the difference. It does not determine why the original delivery gaps happened.

![Queue, missing PCM and trimming in two passes](figures/matched.svg)

| Output | Packet | Rate | Mean of median fill | Missing PCM | Trimmed PCM | Pauses across both passes |
|---|---|---|---:|---:|---:|---:|
| 8 ms | 20 ms | 128 kbps | 53.4 | 235 | 185 | 0 |
| 8 ms | 10 ms | 128 kbps | 46.0 | 557 | 529 | 0 |
| 8 ms | 10 ms | 176 kbps | 45.7 | 559 | 527 | 0 |
| 16 ms | 20 ms | 128 kbps | 55.4 | 584 | 531 | 0 |
| 16 ms | 10 ms | 128 kbps | 48.1 | 838 | 809 | 2 |
| 16 ms | 10 ms | 176 kbps | 47.8 | 829 | 801 | 2 |

Durations are in milliseconds. Missing and trimmed values average two 12-second totals. Changing bitrate had a much smaller effect on these counters than packet duration or output size. The 16 ms setting did worse on this schedule. The player subtracts estimated audio already in the output track when deciding how much decoded PCM to retain. A larger track can therefore leave less decoded audio ready when packets stall.

The original model predicted 563 ms missing for the 8 ms track with 10 ms packets, averaged across rates and passes. The phone recorded 558 ms. Increasing the modeled trim margin from 16 to 24 ms predicted 291 ms missing while median fill rose from 46.0 to 53.3 ms. That gives up roughly the whole queue advantage over 20 ms packets. We therefore explored changing the amount removed at each trim while keeping the trigger unchanged.

## Follow-up on the same phone

We tested one change with an 8 ms track, 10 ms packets and 128 kbps. When the ring crosses its maximum, the existing rule discards samples down to a lower target. The test rule removes only the excess above the maximum. All other thresholds were unchanged. Order was existing, experimental, experimental, existing. See [the four measured runs](../data/matched/clip/summary.csv).

| Rule | Missing PCM per 12 s | Trimmed per 12 s | Mean median fill | Pauses and hardware underruns |
|---|---:|---:|---:|---:|
| Existing | 569.2 ms | 538.7 ms | 46.0 ms | 0 |
| Excess only | 247.6 ms | 201.3 ms | 53.3 ms | 0 |

Our exploratory criterion required at least 25% less missing PCM, at most 4 ms added fill and no increase in pauses or hardware underruns. Missing PCM fell by 56.5%, but fill rose by 7.27 ms. **The change failed the criterion.** Its results were close to those of the original 20 ms configuration on this trace. This was an additional test on the selected schedule, not independent validation. No listening comparison was performed.

## What was held constant

We reused the last 14 nominal seconds of the 10 ms receiver schedule from [the third paired trial](DURATION.md), chosen because it had the largest shortage difference. The S24 FE ran one player at a time. This removes live Wi-Fi delivery and contention between simultaneous players from the replay. The user reported game streaming on the Wi-Fi during this experiment. The probe had no network permission. Other device activity was not controlled.

The source is the [saved socket timing](../data/duration/duration-176000-1/receiver.csv) for lane 0, ticks 1000–2399. This segment has every index. Subtract the time at tick 1000 and round to the nearest millisecond. Each 20 ms packet becomes eligible at the second 10 ms boundary of its source pair. This matches the time the source samples become available and preserves their order. It does not duplicate the original 20 ms network lane. The schedule includes 38 gaps over 50 ms for 10 ms packets, with a maximum of 87 ms.

The laptop pre-encoded the same generated stereo samples at 48 kHz, using the original noise seed and retaining the encoder history before the excerpt. The test app loaded those packets as local assets. Android scheduled each delivery on the player handler. Output samples were zeroed before each write and the app's own track volume was set to zero. The microphone was unused.

## Design and counters

- Each pass crossed two fixed active output sizes (384 and 768 frames) with three settings (10 ms at 128 and 176 kbps, 20 ms at 128 kbps). Automatic track growth was disabled only in the probe. The adaptive decoded-sample reserve remained enabled throughout.
- The second pass reversed the first six settings. We excluded the first two source seconds from each replay. All remaining counters span 12 nominal seconds. Two passes over the same difficult schedule are repeatability checks. They do not sample the frequency of this pattern in everyday use.
- Missing PCM counts empty 4 ms reads and padded tails. Trimming counts discarded decoded samples. These can overlap. Do not sum them. Restart wait measures time between the pause decision and the next play call, separate from shortages. Hardware underruns are a third counter.
- Queue values are medians of smoothed cycle-midpoint estimates. They exclude transport, speaker latency and the original source capture interval. Handler lateness is actual entry time minus requested release time. Android scheduling and decode cost can vary among trials.

## Reproduction

Run `python -B analysis/matched_study.py` with Python 3.10+ and JDK 17+ on PATH. The script checks each scheduled release against the original receiver trace and validates route, capacity, timing order, performance mode, cumulative counters and write errors. It regenerates the [trial table](../data/matched/summary.csv), [one-second windows](../data/matched/windows.csv), [model comparison](../data/matched/check.csv) and chart from the twelve numbered CSVs. The archive reproduces analysis of observed device data. It excludes the separate diagnostic APK and encoded samples.

The model comparison uses observed handler entry and completion times, four writer phases and the [existing PCM model](MODEL.md). The default trim margin is 16 ms for 10 ms packets and 20 ms for 20 ms packets. For 10 ms input we also explore margins of 20, 24 and 30 ms before discarding buffered samples. These alternatives were selected after seeing the first replay pass. They are simulations on this trace only. The model omits pauses, real output scheduling and feedback from changed processing time.
