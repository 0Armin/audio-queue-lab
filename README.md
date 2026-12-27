# Audio Queue Lab

[![Reproduce results](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml)
[Study guide](docs/README.md) · [Data](data/) · [Reproduce](#run-the-analysis) · [Cite](CITATION.cff)

> We cut [Windows capture and encoding delay](docs/CAPTURE.md) by **39%** on average and measured **68–85% less missing audio** with adaptive buffering in [three Wi-Fi trials](docs/WIFI.md).

When you stream audio from a PC to a phone, the phone keeps a little sound ready to play in case the next packet arrives late. A larger buffer can cover longer gaps between packets, but it also adds delay. How much is worth keeping?

## How much did extra buffering help?

We sent the same packets to two players on one phone. After a late packet, one player temporarily kept more audio in reserve. We measured how much audio was missing at playback time over [42 seconds per trial](docs/WIFI.md#sender-pacing-and-repeat-measurements).

| Wi-Fi trial | Missing without reserve | Missing with reserve | Reduction | Extra audio buffered (median) |
|---|---:|---:|---:|---:|
| 1 | 835 ms | 129 ms | 84.6% | 7.4 ms |
| 2 | 814 ms | 165 ms | 79.7% | 13.1 ms |
| 3 | 297 ms | 94 ms | 68.4% | 5.1 ms |

The reserve helped in all three trials, but it added **5–13 ms of buffering**. Both players still paused once in the second trial. These were audio-only tests on one Wi-Fi network.

## Native audio on Android

We built a native Android player so we could control how much audio the phone keeps ready. In our [first phone tests](docs/EXPERIMENTS.md#android-pilot) with 20 ms packets, audio spent a median of **109.80 ms** in the browser's buffer for incoming packets. The native player reported **32.21 ms** of decoded audio waiting to play. These counters cover different stages, so the difference doesn't tell us how much sooner sound reached the speaker.

We later built two [adaptive settings](docs/CONTINUITY.md#what-happens-on-identical-arrivals). **Auto** adjusts the queue limit between **24 and 32 ms**. **Steady** allows **32 to 40 ms**. Both raise the limit when audio runs short and lower it as playback stabilizes.

## How the two settings compared

On a Galaxy S24 FE, Steady kept **6 ms more audio** ready to play than Auto at the median (40 ms versus 34 ms). The player recorded **152 ms of missing audio** with Steady and **165 ms** with Auto.

![Missing audio in three one-minute tests. Steady ran short in 6 intervals, Auto in 15 and Adaptive in 17.](docs/figures/continuity.svg)

Each bar covers about 1.25 seconds. One interval accounted for 94 of Steady's 152 ms of missing audio. An interval can contain several gaps, so these counts cannot tell us how many interruptions were audible.

The live tests ran at different times. We also simulated both settings using the same packet timings from each run. **Steady averaged less missing audio than Auto on all three recordings.** [Phone tests and simulation](docs/CONTINUITY.md)

## Where we found room to improve

| What we tried | What happened |
|---|---|
| [Preparing audio on Windows](docs/CAPTURE.md) | Switching from 20 to 10 ms chunks and letting Windows signal when they were ready cut average capture and encoding delay from **18.36 to 11.26 ms**. At 5 ms, chunks still arrived in pairs. |
| [Spacing packets on Windows](docs/WIFI.md#sender-pacing-and-repeat-measurements) | With a finer timer, the median gap between sends went from **15.14 ms** in the first trial to the intended **10.00 ms** in both repeats. |
| [Preventing premature pauses](docs/STARVATION.md#phone-replay) | The player used to count unrelated gaps as one long shortage. We recorded **29 premature pauses** across two stress tests. Counting only consecutive gaps brought that to **zero** across two repeats. |
| [Checking the simulation against the phone](docs/TRACE_CHECK.md) | We checked the player with the reserve over 126 one-second intervals from the three Wi-Fi trials. Modeling pauses and restarts cut the average absolute error in estimated missing audio from **1.56 to 1.07 ms** per interval. |
| [Asking Chrome to skip buffering](docs/EXPERIMENTS.md#browser-experiment) | Chrome accepted the request. The median buffer stayed at **30 ms** in all eight tests, with or without the request. |
| [Streaming over Wi-Fi](docs/DURATION.md) | The phone buffered less audio with 10 ms packets in **74 of 88 seconds** we compared. In one run, the 10 ms stream had three times as much missing audio. |
| [Testing the speaker alone](docs/EXPERIMENTS.md#speaker-control) | Android reported **zero hardware underruns** in two 15-second tests using a local tone and an 8 ms buffer. |
| [Keeping more audio after a delay](docs/MATCHED.md#follow-up-on-the-same-phone) | One change cut missing audio by **56.5%** in a replay, but added 7.27 ms of buffering. That exceeded our 4 ms budget. |

We also caught [our own measurement code](docs/CONTINUITY.md#the-act-of-measuring-changed-the-workload) preparing reports in a way that could block playback. We moved that work off the audio thread. Fewer gaps lined up with reports afterward, though the network traffic and PC software also changed.

## Why Android missed the gaps

When the player ran out of audio, it filled the gaps with silence. Android still received a full block of sound on time, so its counter showed **zero hardware underruns** even when some of the original audio was missing.

We replayed the stretch of Wi-Fi traffic where the two settings differed most. Over 12 seconds, the player came up short by **557 ms** on average with 10 ms packets and **235 ms** with 20 ms packets. Each total can include many small gaps.

![The 10 ms setting buffered 7.4 ms less audio but had 2.4 times as much missing audio.](docs/figures/replay.svg)

All four runs in this comparison recorded zero hardware underruns. Other settings did trigger the counter. [All 12 runs](data/matched/summary.csv) · [Replay method](docs/MATCHED.md)

## Are smaller packets better?

Changing packet size also changed how the phone managed its buffer. We tried a simpler simulation using four Wi-Fi recordings and six buffer limits per recording.

![Smaller packets had less missing audio in 22 comparisons at equal limits and 17 at similar average buffer levels.](docs/figures/occupancy.svg)

With the same limit, the player lost fewer samples with smaller packets in **22 of 24 comparisons**. The catch was that they kept more audio waiting in all 24. When we compared similar amounts of buffered audio, smaller packets came out ahead 17 times, larger packets twice, and five comparisons had no close match.

[Simulation](docs/FIXED_BUDGET.md) · [Matching method](docs/BASELINE.md) · [All 24 comparisons](data/paired_audit.csv)

We also tested a temporary buffer increase during [simulated stalls](docs/RESERVE.md). Missing audio fell from **527 to 37 ms** over ten seconds, at the cost of about 22 ms more buffering. We still need to test whether a fixed buffer of the same average size would do as well.

## Run the analysis

From the repository folder, run this with Python 3.10+ and JDK 17+ installed.

```sh
python -B verify.py
```

This tests the queue algorithms and rebuilds the tables and charts from saved data. It runs offline without a phone or extra Python packages.

The streaming app used in the phone tests is unpublished. The [study guide](docs/README.md#reproducing-the-work) explains which experiments you can repeat with the [public tools](probes/).

## Credit and reuse

Armin ([@0Armin](https://github.com/0Armin)), *Audio Queue Lab*, 2026. Cite the [first research release](https://github.com/0Armin/audio-queue-lab/releases/tag/v0.1.0) for the original measurements. For later studies, include the commit you used. [Citation file](CITATION.cff) · [Contributing](CONTRIBUTING.md)

[Apache 2.0](LICENSE) covers the original code. [CC BY 4.0](LICENSES/CC-BY-4.0.txt) covers the reports, figures and data compilation where applicable. [Attribution and scope](NOTICE)
