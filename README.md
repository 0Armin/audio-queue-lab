# Audio Queue Lab

[![Reproduce results](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml)
[Study guide](docs/README.md) · [Data](data/) · [Reproduce](#run-the-analysis) · [Cite](CITATION.cff)

We built a Windows-to-Android audio test setup to answer a practical question. **How much delay can we remove before playback starts breaking up?** We measured the sender, traced packets into the phone and replayed the same Wi-Fi traffic through different queue policies.

## What worked on the phone

On a Galaxy S24 FE, our listener heard almost no stuttering on **Steady** and found the delay comfortable. The surprise was how little the total amount of missing audio changed. The shortages were concentrated in fewer parts of the minute.

![Shortfalls over three one-minute runs. Steady had six affected intervals, Auto had 15 and Adaptive had 17.](docs/figures/continuity.svg)

Compared with Auto, Steady kept **6 ms more audio buffered** at the median. Shortfalls appeared in **6 of 48 polling intervals**, down from 15. Total missing audio went from 165 to 152 ms, with 94 ms concentrated in a single interval. Each interval spans 1.25 seconds and can contain several gaps.

Steady raises the queue limit in 4 ms steps from 32 to 40 ms after shortages, then lowers the limit as playback settles. Auto uses the same rule between 24 and 32 ms. When we simulated both policies on identical arrivals, **Steady had less missing audio on all three traces**. The extra room costs delay.

The live runs used one listener, two app builds and a fixed test order. Queue measurements exclude the final path to the speaker. [Live results and replay method](docs/CONTINUITY.md) · [Timing data](data/continuity/)

## What we learned along the way

| Experiment | Result |
|---|---|
| [Windows capture](docs/CAPTURE.md) | Switching from polling with 20 ms packets to 10 ms packets with event-driven capture cut mean packet age from **18.36 to 11.26 ms**. At 5 ms, packets still arrived in pairs. |
| [Chrome loopback](docs/EXPERIMENTS.md#browser-experiment) | Chrome accepted a zero buffer target. The observed median stayed at **30 ms in all eight trials**, including four controls. |
| [Live Wi-Fi](docs/DURATION.md) | The 10 ms stream held less audio than the 20 ms stream in **74 of 88 one-second windows**. In trial three, with different bitrates, the shorter stream ran short by 795 ms versus 257 ms. |
| [Phone speaker](docs/EXPERIMENTS.md#speaker-control) | With a continuous local tone, the phone sustained an **8 ms output buffer** in two 15-second trials without an underrun. |
| [Trimming excess audio](docs/MATCHED.md#follow-up-on-the-same-phone) | Discarding only the excess cut missing audio by **56.5%** on one replay. We ruled it out because the extra 7.27 ms of buffering exceeded our 4 ms budget. |

**Our diagnostics could interrupt playback.** We matched 3,358 packets across the sender and phone. We found 31 gaps longer than 25 ms at the native player that were absent at the preceding stage. Of those, 22 began within 20 ms of a diagnostic poll. We found the audio thread preparing reports while holding a lock shared with playback. We moved that work to a separate thread. Fewer gaps coincided with polls in later runs, though traffic and the host build also changed. [How we traced the gaps](docs/CONTINUITY.md#the-act-of-measuring-changed-the-workload)

## Why Android reported zero underruns

Two muted phone replays averaged **557 ms of missing audio over 12 seconds**. Both used 10 ms packets, an 8 ms output buffer and 128 kbps audio. The player kept Android's output buffer fed by padding incomplete writes. Counting the missing samples revealed shortfalls that the hardware counter missed.

We chose the Wi-Fi recording with the largest difference in missing audio between the two streams. We used the last 14 seconds of its 10 ms stream to schedule both packet sizes. For each 20 ms packet, we waited for the second half of its audio to arrive. We replayed each setting twice and excluded the first two seconds as warm-up.

![The 10 ms configuration kept 7.4 ms less audio queued and ran short by 556.8 ms, compared with 234.6 ms for 20 ms packets.](docs/figures/replay.svg)

The two 20 ms runs used the same buffer and bitrate. All four runs finished without a pause or hardware underrun. The 10 ms configuration kept about 7 ms less audio queued but ran short by **2.4 times as much** as the 20 ms configuration. The chart averages two run medians for queue fill and two run totals for missing samples. A shortfall of 557 ms could span many small gaps.

The six runs with a 16 ms output buffer recorded **four pauses and three hardware underruns**. The [full twelve-run table](data/matched/summary.csv) includes both buffer sizes and a second bitrate. [Replay procedure](docs/MATCHED.md)

## Does packet duration explain the difference?

The phone changed its trimming and smoothing behavior with packet duration. To isolate one part of that comparison, we simulated a simpler player on four recorded arrival schedules. Each row below reuses one recording at six queue limits.

![At equal limits, 10 ms batches had less missing audio in 22 comparisons and tied in two. At matched average fill, 17 favored 10 ms, two favored 20 ms and five lacked overlap.](docs/figures/occupancy.svg)

At equal limits, 10 ms batches had fewer missing samples in 22 of 24 comparisons and tied in two. They also kept **more audio queued in all 24**. When we matched average fill by interpolation, 17 comparisons favored 10 ms and two favored 20 ms. Five had no match within the measured range. These comparisons share four recordings, so they cannot establish which packet duration will work best on another network.

[Fixed-limit simulation](docs/FIXED_BUDGET.md) · [Matching method](docs/BASELINE.md) · [All 24 comparisons](data/paired_audit.csv)

## Other queue policies

- **Recorded Wi-Fi traffic.** A [relative-delay policy](docs/BASELINE.md) substantially reduced missing audio on one of four recordings. The other three showed small differences in both directions.
- **Synthetic stalls.** In a separate [BurstReserve stress test](docs/RESERVE.md), missing audio fell from 527 to 37 ms over ten seconds. The estimated queue grew by about 22 ms. We have yet to compare this controller with fixed limits at equal average fill.

## Run the analysis

With Python 3.10+ and JDK 17+ on your path, run this from the repository root.

```sh
python -B verify.py
```

The verifier runs offline in a temporary directory, tests the controllers and compares regenerated tables and figures with the committed files. No phone or third-party Python packages are needed.

**Hardware replication is separate.** The streaming player and diagnostic APK used in the phone trials are unpublished. The [public probes](probes/) cover individual stages. The [study guide](docs/README.md#reproducing-the-work) explains what you can repeat with each one.

## Credit and reuse

Armin ([@0Armin](https://github.com/0Armin)), *Audio Queue Lab*, 2026. Cite the [first research release](https://github.com/0Armin/audio-queue-lab/releases/tag/v0.1.0) for the original measurements. For later studies, include the commit you used. [Citation file](CITATION.cff) · [Contributing](CONTRIBUTING.md)

[Apache 2.0](LICENSE) covers the original code. [CC BY 4.0](LICENSES/CC-BY-4.0.txt) covers the reports, figures and data compilation where applicable. [Attribution and scope](NOTICE)
