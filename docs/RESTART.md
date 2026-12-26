# Does faster restart restore continuous audio sooner?

**Keep the current threshold.** The adaptive player paused once in 126 seconds of measured Wi-Fi playback across three runs. Restart logic only runs after a pause. It cannot reduce steady playback latency. Earlier restart helped with predictable delivery and often split one interruption into several when delivery stalled again.

## Recorded incident

We replayed the adaptive lane from the [paced silent run](TRACE_CHECK.md) with its 10 ms packets. These are simulated output times from the first packet completion after the pause. The comparison averages four possible writer phases for the **same incident**.

| Restart rule | First source audio | Start of 120 ms continuous audio | Uncovered in first second | Additional pauses |
|---|---:|---:|---:|---:|
| Existing adaptive threshold | 75.9 ms | 75.9 ms | 75.9 ms | 0 |
| Cap at one packet | 2.5 ms | 89.5 ms | 69.5 ms | 1 |
| Cap at two packets | 63.5 ms | 89.5 ms | 69.5 ms | 0 |
| Two packets close together | 75.0 ms | 75.0 ms | 75.0 ms | 0 |

The first returning packet was followed by about 61 ms without another completion. Playing it immediately advanced the first output by 73.4 ms but delayed sustained recovery by 13.7 ms. It saved only 6.4 ms of uncovered time. The previous study's 84.48 ms restart wait starts at the pause decision and ends at rebuffering. This study starts later at the first returned packet and includes a modeled output phase. Neither measures acoustic latency.

## New 20 ms schedules

Exploration suggested that two regularly spaced packets could support faster restart. On new seeds we capped the restart floor at 40 ms only when two successive completions were 16–24 ms apart. This leaves steady playback and the initial start unchanged.

Mean time to the start of 120 ms continuous output for a 12 ms track follows. Each row uses 24 schedules and four paired phases.

| Delivery after the stall | Existing threshold | Spacing rule | Cases with extra breaks |
|---|---:|---:|---:|
| Regular | 42.38 ms | 22.56 ms | 0 / 96 |
| Regular plus timing variation | 166.09 ms | 165.13 ms | 0 / 96 |
| Third packet delayed | 103.57 ms | 110.52 ms | 96 / 96 |

With a late third packet, the spacing rule also triggered a second pause in 66 of 96 cases. It did reduce uncovered time from 103.57 to 70.44 ms and discarded audio from 50.06 to 16.66 ms on average. Our decision gives priority to avoiding repeated interruptions. This is a design judgment. A listening study would be needed to establish preference. At 8 and 16 ms track capacities the late-third-packet condition also added breaks in all paired cases.

## How to reproduce

Run `python -B analysis/restart_study.py` with Python 3.10+ and JDK 17+ on PATH. The [72 summary rows](../data/restart.csv) cover 16 recorded-event replays, 3,072 exploratory simulations and 3,456 validation simulations. The 6,544 replays share input schedules and phases and do not represent independent phone trials.

- The inherited [queue model](MODEL.md) consumes a burst every 4 ms and pauses on twelve consecutive empty reads. At each start it prepares the track plus one pending burst. We place output slots 4 ms apart, beginning 1–4 ms after restart. Each slot contains the fraction supplied by decoded samples followed by any padding. We check that a flush cannot remove pending source-backed samples and that output intervals never overlap. A hand-calculated timeline checks adjacent bursts, gaps and clipping at the one-second boundary.
- The clock starts on the first packet ready after the first pause and is identical across policies in each pair. The first and second seconds are scored separately as 1,000 ms minus the union of source-backed intervals. This includes both stopped time and padding without double counting. The longest gap includes initial waiting. Breaks count gaps of at least 4 ms following output and starting in the first second. Stable and sustained report the onset of at least 60 and 120 ms of uninterrupted source samples. Smaller gaps can reset these measures. Repeat pauses and trimming are tracked through the end of the trace.
- Exploration uses seeds 2101–2124, 10 and 20 ms packets and a 12 ms track. At second four a hold of 86–98 ms begins. The backlog returns together, one or two packets precede an additional 48–80 ms hold, or the stream resumes its ordinary cadence with a persistent time shift. The close-packet rule caps the floor at two packet durations when completions are at most 6 ms apart.
- Validation uses seeds 3101–3124, 20 ms packets and 8, 12 and 16 ms tracks. It adds 0–12 ms uniform timing variation to the shifted schedule in one condition. Another condition delivers two ordinary shifted packets and delays the third by an additional 48–80 ms with later packets queuing behind it. The model preserves packet order and service times. The recorded event informed the stress cases. The new schedules are synthetic.
- The simulation omits real device reactivation delays, hardware scheduling misses, waveform content, concealment quality and speaker acoustics. Source coverage is a continuity proxy. The incidence of pauses in these short recordings cannot establish their frequency in ordinary use.

## Priority for further work

Investigate the normal playback path before changing restart behavior. Track queued audio, missing samples, discarded samples and gaps together. Keep the 10 ms recorded stream separate from 20 ms simulations. For a future device run, record time to first output and time to sustained output separately so a brief false start cannot be mistaken for successful recovery.
