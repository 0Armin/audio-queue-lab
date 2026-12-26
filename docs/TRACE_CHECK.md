# Does the replay reproduce the phone counters?

**The largest error exposed a blind spot in the metric.** After twelve consecutive empty reads, the phone pauses output and waits to rebuild its queue. While paused, it stops reporting empty reads. A smaller missing-sample count can therefore coexist with a long interruption.

![Adaptive player comparison across three phone traces](figures/trace_check.svg)

## Comparison before and after modeling pauses

Each row sums the adaptive player's missing PCM counter over 42 nominal seconds. Durations are in milliseconds. The simulator uses recorded packet handler entry and completion timestamps. Both model columns use identical inputs.

| Wi-Fi run | Phone | Original model | With pause and restart |
|---|---:|---:|---:|
| Initial | 129.08 | 123.14 | 123.14 |
| Paced silent | 165.29 | 238.19 | 176.72 |
| Paced audible | 93.94 | 90.28 | 90.28 |
| Total | 388.31 | 451.60 | 390.14 |

The nearly equal revised and recorded totals hide errors in both directions. Across 126 adaptive-player windows, mean absolute error in missing PCM fell from 1.56 to 1.07 ms per window. For the control player it fell from 4.31 to 3.84 ms. The original model's mean absolute error in the window median of estimated queue fill was 1.44 ms for the adaptive player and 0.56 ms for control. These numbers measure agreement with software counters.

In the original model, 24 of 29 adaptive-player windows with at least 4 ms missing were detected. Five were missed and six other windows were flagged incorrectly. The 4 ms cutoff corresponds to one nominal writer burst. It is an exploratory diagnostic threshold.

### The pause at packet 4141

In the paced silent run, the adaptive handler completion intervals ending at packets 4141 and 4142 were 76.745 and 61.046 ms. The empty counter increased by 12 and the padded counter by 94 frames, for 49.96 ms of missing PCM. The pause counter increased once. During the second interval the shortage counters did not advance.

In packets 4100–4199 the original simulator counted 111.46 ms missing. The revised simulator averaged 50.00 ms missing and **84.48 ms waiting for restart**. This wait is a separate model estimate, measured from the pause decision to the first packet that satisfies the restart threshold. Neither summing these numbers nor treating the lower shortage counter as an improvement gives measured audible silence. Audio already in flight, flushes, fades and output startup matter.

Both real players paused during the same incident. The revised model reproduced that event in all four phases and generated no other pauses. The change was made after inspecting this incident. One shared event cannot independently validate restart behavior. No revised policy was installed on the phone.

## Reproduce

Run `python -B analysis/trace_check.py` with Python 3.10+ and JDK 17+ on PATH. It regenerates the [figure](figures/trace_check.svg), [per-trial summary](../data/trace_check.csv) and [time-aligned windows](../data/trace_windows.csv).

- Each of six Wi-Fi lanes and four stress trials uses the actual controller assignment. The historical benchmark requested three 192-frame bursts at 48 kHz, so the model uses a nominal 12 ms track. Active capacity was not logged per packet.
- The first 200 packets are warmup. Each window contains 100 consecutive 10 ms packets, so wall-clock duration varies. We difference cumulative counters across window boundaries and calculate median smoothed fill within each window. Model values average four writer phases before scoring. The 372 windows include 252 Wi-Fi and 120 stress windows. They are correlated.
- The original replay remains unchanged. A comparison subclass counts consecutive completely empty pulls, stops on the twelfth, and uses the existing queue startup threshold to resume. Checks cover an intervening successful pull, counter freeze, restart wait and pre-pause equivalence.
- The phone input timings are reused and were seen during earlier exploration. This tests internal consistency on recorded 10 ms streams. It does not validate the synthetic 20 ms case, an 8 ms output track, independent writer stalls, or speaker latency.

**Measurement priority.** Future trials should record the times of the last successful read, pause, playback restart and first successful output write. Report wait duration alongside missing PCM and trimming. Treat low shortage counts during a pause as incomplete evidence of continuity.
