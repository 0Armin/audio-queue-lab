# Comparing queue policies on recorded arrivals

## One recording drives the apparent benefit

On the third Wi-Fi recording, a policy that adjusted the ring limit in response to recent arrival delays had substantially fewer missing samples than fixed limits at comparable average occupancy. On the other three recordings the differences were small and changed sign. This is an offline development result. The [policy table](../data/policies.csv) compares fixed limits with the Python `DelayCap` estimator. Neither the [Java BurstReserve controller](../controller/BurstReserve.java) nor the phone's Auto and Steady modes appear in that table. The fixed grid ends at 64 ms and the adaptive target can reach 100 ms. We score only the shared range of measured average fill. A direct comparison with BurstReserve at matched fill remains open.

| Recorded run | 10 ms batches | Shared range width | 20 ms batches | Shared range width |
|---|---:|---:|---:|---:|
| 128000-0 | −4.2 | 14.2 | +6.5 | 16.3 |
| 128000-1 | +5.7 | 12.0 | −2.3 | 10.6 |
| 176000-1 | −352.7 | 17.5 | −301.8 | 20.9 |
| 176000-0 | +1.8 | 9.5 | +3.5 | 9.7 |

Entries are the interpolated change in missing PCM (ms over 19 s), averaged across the shared occupancy range (ms). Negative values favor the adaptive policy. Each column uses the stream recorded at that duration. The 20 ms stream used 128 kbps in all runs. The run prefix is the bitrate of the 10 ms stream. Avoid comparing columns as if only the duration changed.

For example, in 176000-1 at 10 ms, a fixed 48 ms limit averaged 37.04 ms in the ring with 658.5 ms missing. The 0.90 quantile averaged 37.36 ms with 202.5 ms missing. We selected this example after inspecting the results. It does not choose a deployment setting.

[All settings](../data/policies.csv) · [Overlap scores](../data/overlap.csv) · [Protocol commit](https://github.com/0Armin/audio-queue-lab/blob/1673e6b/docs/BASELINE.md)

## Checking the original paired comparison

![Outcomes for each recording and limit, before and after matching mean queue fill](figures/occupancy.svg)

At equal limits the original 10 ms arm had fewer missing samples in 22 cells and tied in two. At matched occupancy the interpolated result favors 10 ms in 17 cells and 20 ms in two. Five fall outside the reference range. Both reversals were at the 48 ms setting. Relative to the interpolated 20 ms curve the 10 ms arm had 13.33 ms more missing in 128000-0 and 2.12 ms more in 176000-1. All four 64 ms cells and the 48 ms cell in 176000-0 lack overlap. Blank cells in the [audit](../data/paired_audit.csv) mean no estimate.

Occupancy is a receiver metric. It excludes the wait to form a packet, an average of roughly half a packet for uniformly produced samples, as well as decode time and hardware output delay. Even equal occupancy does not establish equal audible delay.

## How the adaptive limit works

This independent Python implementation combines relative-delay estimation with an experimental ring policy. The following references point to WebRTC revision db76b2d3. No WebRTC implementation is bundled.

- [Arrival history](https://webrtc.googlesource.com/src/+/db76b2d3d94435aee98704dc1449b56496a4bbda/modules/audio_coding/neteq/packet_arrival_history.cc) and [history window](https://webrtc.googlesource.com/src/+/db76b2d3d94435aee98704dc1449b56496a4bbda/modules/audio_coding/neteq/decision_logic.cc). Subtract media time from arrival time. Subtract the smallest such offset in the last two seconds of media time. A constant clock offset cancels.
- [Delay settings](https://webrtc.googlesource.com/src/+/db76b2d3d94435aee98704dc1449b56496a4bbda/modules/audio_coding/neteq/delay_manager.h) and [underrun optimizer](https://webrtc.googlesource.com/src/+/db76b2d3d94435aee98704dc1449b56496a4bbda/modules/audio_coding/neteq/underrun_optimizer.cc). Starting with the second accepted arrival, track the largest relative delay. When more than 500 ms have passed, add the previous maximum to a histogram and start the next interval with the current packet. Arrival-triggered intervals can still depend on packet cadence.
- [Histogram](https://webrtc.googlesource.com/src/+/db76b2d3d94435aee98704dc1449b56496a4bbda/modules/audio_coding/neteq/histogram.cc). Our floating-point approximation gives the first observation full weight. After update n the retention factor for the next update is min(0.983, 1 − 2/(n + 1)). The selected bucket is the first whose cumulative mass reaches the requested quantile.

We use 250 buckets of 4 ms and saturate the last bucket. Start with a 20 ms target, then use the selected bucket's upper edge. At each arrival add one packet duration to the target, clamp to 20–100 ms and evict only the oldest excess. Raising a limit creates space but cannot refill an empty queue. Duplicate or older media timestamps are ignored. A backward clock jump or gap over two seconds resets the estimator. Recorded traces must be ordered. The model omits reordering optimization, concealment, time stretching and hardware output. It does not benchmark the full NetEq player.

Run `python -B verify.py` from the repository root. The [estimator tests](../analysis/test_baseline.py) exercise two worked packet sequences, gap reset, duplicate handling, clock offset, the strict 500 ms boundary, changing ring limits and overlap calculations. The [comparison script](../analysis/baseline.py) writes 104 settings, eight overlap scores and 24 audit rows. Seven settings are dominated. No occupancy inversions occurred. All eight policy comparisons passed the 4 ms overlap requirement.

The estimator sees only past and current arrivals. The curve comparison uses entire runs and cannot choose an operating point online. The next test must freeze a single deployable setting before collecting new sessions and include the actual Android reserve policy. The listening session on v0.19 has separate telemetry and is excluded here.

## Development protocol

We keep the [paired batching control](FIXED_BUDGET.md) intact. A second analysis uses the actual socket arrival times for both lanes of each [live run](DURATION.md). Lane 0 carried 10 ms packets. Lane 1 carried 20 ms packets and its tick advances by two. A tick always represents 10 ms. Use each timestamp as recorded, with tick 200 of lane 0 as the common origin. Keep missing ticks missing. The first run lacks four 10 ms packets after warm-up. Neither stream is a new validation session.

Compare policies **within each packet duration**. Both receive identical arrival events, 4 ms reads, writer phases, measurement window and oldest-sample clipping. Sweep fixed caps of 20, 24, 32, 40, 48 and 64 ms and adaptive quantiles of 0.50, 0.70, 0.85, 0.90, 0.95, 0.98 and 0.99. Report every setting including dominated points. Average the four phases inside each run. Report missing and trimmed PCM, longest short-read streak and time-weighted occupancy. The ring excludes decoder and hardware delay. At a given packet duration both policies have the same framing cost.

For each run and duration, flag settings with another setting of the same policy using no more mean occupancy and no more missing PCM and improving at least one. Collapse identical points for comparison only. Connect consecutive nondominated points with straight segments, without a convex hull. Over the intersection of the two curves, integrate the adaptive minus fixed shortfall by trapezoids at all knots and divide by overlap width. Negative favors adaptive. Report overlap and all exclusions. With less than 4 ms of shared occupancy range, withhold the score. This development threshold is one writer burst. These are interpolated summaries, not observed performance at every intermediate latency.

Keep the original paired comparison separate. As an audit, interpolate the original 20 ms curve at each original 10 ms occupancy without dropping dominated points. Never extrapolate. Report the raw difference and whether the corresponding fixed-limit result changes direction. Neither analysis estimates population uncertainty from repeated phases, settings or seconds.
