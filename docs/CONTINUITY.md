# When shortfalls cluster

[Project home](../README.md) · [Data](../data/continuity/) · [Analysis](../analysis/continuity.py)

One listener reported almost no stuttering on Steady and found the delay comfortable. The total amount of missing audio barely changed from Auto. The timing offers one possible explanation for the listening impression. Most of Steady's missing samples accumulated during a single polling interval.

## Three minutes on home Wi-Fi

We used one Galaxy S24 FE, a Windows sender, native playback and 10 ms packets. Each row covers a separate minute, in test order. The first two runs used the updated diagnostic build of the receiver (0.22). The third used 0.23, which added Steady. We kept each queue setting fixed for the full run. Each run had zero hardware underruns and no increase in WebRTC's audio packet loss counter.

![Missing audio across 48 intervals. Steady has fewer affected intervals but the largest peak.](figures/continuity.svg)

| Queue | Median buffered | Missing PCM | Discarded PCM | Intervals with a shortfall | Worst interval |
|---|---:|---:|---:|---:|---:|
| Auto | 34 ms | 165 ms | 165 ms | 15/48 | 26 ms |
| Adaptive | 36.67 ms | 242.5 ms | 263.43 ms | 17/48 | 71.73 ms |
| Steady | 40 ms | 152 ms | 184 ms | 6/48 | 94 ms |

The renderer counts samples it needed but didn't have. It can still submit a padded write on time. A discard happens when the player drops samples to control queue growth. Neither counter measures how many clicks a person hears. The median includes PCM waiting in the ring and in Android's output track. It excludes time before those queues and the final path to the speaker.

We sampled 49 times at 1.25 s intervals, taking differences between adjacent cumulative counters. Cached stats could be nearly a second old. **94 ms is the sum within one interval**, possibly several separate shortages. That interval fell outside the detailed packet capture. The listener knew which setting was active. We didn't randomize order, match the program material or hold network conditions constant. These three minutes cannot establish a typical effect or a preferred setting for other devices.

## What happens on identical arrivals?

Auto allows 24–32 ms in the PCM ring. Steady raises both bounds by 8 ms. Both start at the lower bound. After a shortfall the cap rises by 4 ms, up to the ceiling. After four quiet seconds it falls by 1 ms, then by another millisecond per second until it reaches the floor. A gap over 200 ms resets the cap. Raising the cap lets the player retain more of a catch-up burst. It doesn't pause playback to fill the queue. Adaptive uses a separate policy and appears here only as a source of arrival times.

We replayed each recorded ingress schedule twice. Each column gives mean missing PCM across 16 starting phases of the same simulated writer.

| Source of arrival times | Packets | Auto | Steady |
|---|---:|---:|---:|
| Auto run | 2,876 | 72.12 ms | 35.25 ms |
| Adaptive run | 2,875 | 63.06 ms | 32.25 ms |
| Steady run | 2,876 | 48.75 ms | 16.50 ms |
| Earlier paired pilot, affected by instrumentation | 3,358 | 1,318.62 ms | 912.06 ms |

Only the middle portion of each recent run has detailed timing. The replay starts empty, adds 480 frames per arrival at 48 kHz, trims to the cap, and starts draining when it first reaches the cap. It consumes 192 frames every 4 ms with initial offsets from 0 to 3.75 ms in 0.25 ms steps. A scheduled write at an arrival time runs first once playback has started. The simulation ends at the final packet. It omits decoding, device scheduling, clock drift and audio output. Phases are sensitivity checks, not independent trials. The extra room costs buffering. This isn't an equal-delay comparison.

## The act of measuring changed the workload

An earlier pilot matched 3,358 consecutive sender packets to receiver records using RTP timestamps and checked payload lengths. One RTP step was 547 samples at a capture discontinuity. The other steps were 480. The replay treats each payload as 480 decoded frames. We measured spacing within each clock domain.

| Intervals over 25 ms | Capture wake | Socket acceptance | WebView worker | Native ingress |
|---|---:|---:|---:|---:|
| Paired pilot | 0 | 3 | 40 | 66 |

In 64 of the 66 long ingress intervals, the corresponding Windows socket writes finished at most 15 ms apart. Socket acceptance tells us nothing about the exact time a packet went on the wire. The path to the worker includes transport, Wi-Fi, WebRTC and browser scheduling.

Of the 31 long ingress intervals with worker spacing at most 25 ms, **22 began within 20 ms of an estimated poll start**. The app serialized a diagnostic report on the audio input thread while holding a lock shared with the renderer. We moved serialization to a separate worker, copied bounded snapshots under the lock and allowed one export at a time.

In the follow-ups we kept status polling on, enabling detailed reports only for the middle 30 seconds. The corresponding counts near polls were 2/10, 1/12 and 0/6. The smaller overlap is encouraging. The host build and traffic also changed. The 25 ms gap and ±20 ms alignment windows are exploratory. We need a randomized comparison of polling cadences to estimate the effect of measurement itself.

## Earlier hotspot pilot

During a separate test series the A73 provided a hotspot and the S24 FE remained the receiver. The 20 ms profiles with fixed 24 and 32 ms caps accumulated 884 and 140 ms of shortfall in roughly 31 seconds each. The 32 ms setting sounded smoother to the listener but less synchronized. The [summary](../data/continuity/summary.csv) also retains the 48 ms, Adaptive and Auto pilots. Only the Adaptive pilot used 10 ms packets. Settings, traffic, output buffering and builds varied. We can't rank the hotspot against the home router from these runs.

## Reproduce the tables

Run `python -B analysis/continuity.py` from the repository root. Run `python -B verify.py` for the regression tests and full offline check.

- [polls.csv](../data/continuity/polls.csv) holds per-run elapsed time, cumulative counters rebased to the first sample, sampled ring plus track occupancy, ring cap where available, and round-trip time. The five pilot rows in the summary use different poll counts and cadence from the home runs.
- [paired.csv](../data/continuity/paired.csv), [auto.csv](../data/continuity/auto.csv), [adaptive.csv](../data/continuity/adaptive.csv) and [steady.csv](../data/continuity/steady.csv) contain deduplicated timing windows. Each clock starts at its first observed packet. Subtract adjacent rows within a column. Never subtract timestamps across columns to infer latency.
- `samples` is the RTP timestamp step, with zero at the start. `poll_offset_us` is ingress time minus the nearest estimated diagnostic poll time. We aligned elapsed poll times to Android monotonic time using the median offset of live snapshots without an armed trigger. Frozen trigger timestamps can predate the poll.
- The [stage counts](../data/continuity/stages.csv), [replay results](../data/continuity/replay.csv), live summary and chart regenerate from these tables. Raw session logs, audio, absolute clocks and identifiers are excluded. The exported tables support reanalysis of timing, not independent verification of the original stream pairing or a new hardware capture.

These are development observations. The [planned independent evaluation](PLAN.md) remains open.
