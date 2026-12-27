# Audio Queue Lab

[![Reproduce results](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml)
[Research plan](docs/PLAN.md) | [Full study](docs/README.md) · [Measurements](data/) · [Run the analysis](#run-the-analysis) · [Cite](CITATION.cff)

We study the trade-off between delay and interruptions in streamed audio. In our latest phone test, the listener heard almost no stuttering and found the delay comfortable. The Galaxy S24 FE still ran short by **152 ms in one minute**.

## A quieter minute with one rough patch

![Shortfalls in three live runs. Steady had six affected polling intervals, Auto had 15 and Adaptive had 17.](docs/figures/continuity.svg)

Moving from Auto to Steady raised the median amount of buffered audio from 34 to 40 ms. The total shortfall changed only slightly, from 165 to 152 ms. What changed most was the spread. **Steady ran short in 6 of 48 intervals**, compared with 15 for Auto. One interval accounted for 94 ms of Steady's total.

These were separate live runs with one listener. Replaying the same arrivals through both queue policies also favored Steady on all three traces, at the cost of a larger buffer. We also found that collecting diagnostics could interrupt audio processing.

[Live results, replay and measurement checks](docs/CONTINUITY.md) · [Timing data](data/continuity/) · [Reproduce the chart](analysis/continuity.py)

## How can playback run short with zero hardware underruns?

The Galaxy S24 FE reported **zero hardware underruns and zero playback pauses** on four muted replay runs. Yet the player sometimes had too few decoded samples to fill a write. In the 10 ms configuration those shortages averaged 557 ms of audio over 12 seconds.

![At 20 ms, the queue averaged 53.4 ms and the shortfall was 234.6 ms. At 10 ms, the queue averaged 46.0 ms and the shortfall was 556.8 ms.](docs/figures/replay.svg)

The 10 ms configuration ran short by **2.4 times as much** as the 20 ms configuration. We replayed the same difficult stretch of Wi-Fi traffic twice per setting, with the same bitrate and output buffer. The queue bars average the two run medians. The shortfall bars average the two 12-second totals. A shortfall of 557 ms means the missing samples would take that long to play. The replay ran muted, so we couldn't judge how audible those gaps would be.

[Replay procedure](docs/MATCHED.md) · [Individual runs](data/matched/summary.csv)

## What changed when we fixed the queue limit?

The original player changed its trimming thresholds and smoothing rate with packet duration. We couldn't separate the effect of packet size from those policy changes. So we replayed four recorded arrival streams in a simpler simulation with six fixed limits and no adaptive controller.

The result went the other way. At the same limit, 10 ms batches had **less missing audio in 22 of 24 comparisons** and tied in two. They also kept **more audio queued in all 24**. Those comparisons reuse four recordings. We still need to compare continuity at the same measured delay.

[Fixed-budget results and assumptions](docs/FIXED_BUDGET.md) | [All comparisons](data/fixed_budget.csv)

At similar **measured occupancy**, two comparisons reversed and five had no fair match. A separate simulation using the actual 10 and 20 ms streams found a large benefit from an adaptive limit on just one of the four recordings. [See the comparison and its limits](docs/BASELINE.md)

## How often was the live queue smaller?

On live Wi-Fi, the 10 ms stream had a smaller queue in **74 of 88 seconds**. The second run was close. In the third, the shorter packets had a smaller queue for 17 seconds out of 22, yet the player ran short by 795 ms against 257 ms for the longer packets.

![One-second comparisons across four runs. The 10 ms stream had a smaller queue in 22, 14, 17 and 21 of the 22 windows in each run.](docs/figures/windows.svg)

The two players ran together. Their output buffers could grow independently, and we raised the bitrate of the 10 ms stream halfway through the experiment. That's why we went back to the third run and replayed its timing with one player and fixed settings. [Live trial design and results](docs/DURATION.md)

## Could we keep more samples after a stall?

When the queue fills up, the player discards some audio to catch up. We tried discarding only the amount above the limit. On the same replay, that cut the shortfall by **56.5%**, but added **7.27 ms** to the queue. We'd set a limit of 4 ms. That increase nearly matched the original difference between configurations.

[Trimming experiment](docs/MATCHED.md#follow-up-on-the-same-phone) · [Four follow-up runs](data/matched/clip/summary.csv)

## Other findings

| Experiment | What we measured |
|---|---|
| [Windows capture](docs/CAPTURE.md) | Mean packet age fell from 18.36 to 11.26 ms with shorter packets and event-driven capture. At 5 ms, packets still arrived in pairs because the device supplied 10 ms of audio at a time. |
| [Chrome loopback](docs/EXPERIMENTS.md#browser-experiment) | Chrome accepted a request for zero buffering. The observed median stayed at 30 ms in all eight trials, including the four controls. |
| [Phone speaker](docs/EXPERIMENTS.md#speaker-control) | With samples always available, an 8 ms output buffer ran twice for 15 seconds without an underrun. |
| [Temporary reserve](docs/RESERVE.md) | During periodic stalls in a separate stress test, the shortfall fell from 527 to 37 ms over ten seconds. The queue grew by about 22 ms. |

**Did the phone sound 7 ms faster?** We can't tell. The microphone added an unknown delay. The [full study](docs/README.md) explains what each clock measured and where the evidence stops.

## Run the analysis

You'll need Python 3.10+ and a JDK 17+ with `java` and `javac` on your path.

```sh
git clone https://github.com/0Armin/audio-queue-lab.git
cd audio-queue-lab
python -B verify.py
```

The check runs offline in a temporary directory. It compares regenerated results and figures with the files in this repository. No phone or Python packages are needed. See the [reproduction guide](docs/README.md#reproducing-the-work) for individual commands and hardware requirements.

## Credit and reuse

Armin ([@0Armin](https://github.com/0Armin)), *Audio Queue Lab*, 2026. Cite the [first research release](https://github.com/0Armin/audio-queue-lab/releases/tag/v0.1.0) for the original measurements. For later studies, include the commit you used. [Citation file](CITATION.cff) · [Contributing](CONTRIBUTING.md)

[Apache 2.0](LICENSE) covers the original code. [CC BY 4.0](LICENSES/CC-BY-4.0.txt) covers the reports, figures and data compilation where applicable. [Attribution and scope](NOTICE)
