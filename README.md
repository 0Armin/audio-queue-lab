# Audio Queue Lab

**How much audio should a player keep in reserve when Wi-Fi stalls?**

[![Reproduce results](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml/badge.svg)](https://github.com/0Armin/audio-queue-lab/actions/workflows/verify.yml)
[![Code license](https://img.shields.io/badge/code-Apache_2.0-17667a)](LICENSE)
[![Research license](https://img.shields.io/badge/research-CC_BY_4.0-17667a)](LICENSES/CC-BY-4.0.txt)

[Reproduce](#reproduce-the-results) · [Experiments](#explore-the-evidence) · [Methods](METHODS.md) · [Cite](#cite-this-work)

On a Samsung Galaxy S24 FE, switching from 20 ms to 10 ms Opus packets reduced the estimated playback queue by **7.4 ms**. The cost was **2.4× as much missing audio** during a replay of one particularly difficult 12-second stretch of Wi-Fi traffic.

| Packet duration | Median queue¹ | Missing PCM per replay | Discarded PCM per replay |
|---|---:|---:|---:|
| 20 ms | 53.4 ms | 235 ms | 185 ms |
| 10 ms | 46.0 ms | 557 ms | 529 ms |

¹ Mean of two trial medians. The other columns average two trial totals. Both settings used 128 kbps, one player and an 8 ms output track. Missing PCM measures the shortfall in decoded samples. It does not measure how long a listener heard silence.

![Two replay passes at each output size, packet duration and bitrate on the Galaxy S24 FE](matched.svg)

[Inspect individual trials](data/matched/summary.csv) · [Read the replay protocol](MATCHED.md) · [Review the analysis](matched_study.py)

**What to measure when tuning a player**

Track queue depth, missing samples and discarded samples together. Both 8 ms configurations above reported zero pauses across two passes, even though their sample shortfalls differed by more than a factor of two. A pause counter alone would have missed the tradeoff.

## Reproduce the results

Use Python 3.10+ and a JDK 17+ with `java` and `javac` on your path. No Python packages, audio devices or network access are required once you have the files.

```sh
git clone https://github.com/0Armin/audio-queue-lab.git
cd audio-queue-lab
python -B verify.py
```

The verifier runs the tests, regenerates outputs in a temporary directory and compares them with the published files. The final line should read `Verified 19 saved outputs from 10 offline analyses.`

To collect fresh measurements, start with the [browser loopback instructions](EXPERIMENTS.md#repeat-the-experiment) or the [Android speaker probe](android/README.md). The custom player used to collect the paired and replay trials is outside this release. You can reproduce the analysis of those trials from the included data.

## Explore the evidence

| Question | Observation | Study |
|---|---|---|
| Can the sender release packets earlier? | Mean estimated packet age fell from 18.36 to 11.26 ms when moving from 20 ms polling to 10 ms event-driven capture on one Windows endpoint with synthetic encoder input. | [Capture](CAPTURE.md) · [Opus cost](OPUS.md) |
| Does the queue shrink on live Wi-Fi? | The 10 ms lane had less queued audio in 74 of 88 paired windows. The simultaneous players used different active track sizes. | [Live trials](DURATION.md) · [Controlled replay](MATCHED.md) |
| Does requesting zero buffering work? | All eight Chrome loopback trials had a median observed jitter buffer of 30 ms, including four zero-target requests. | [Browser trials](EXPERIMENTS.md#browser-experiment) · [Methods](METHODS.md) |
| What happens after a stall? | Underrun counts can miss discarded samples and gaps during a restart. | [Starvation](STARVATION.md) · [Trace checks](TRACE_CHECK.md) · [Restart](RESTART.md) |
| How much reserve helps? | Simulations explore how writer timing, capacity and trimming affect the next interruption. | [Model](MODEL.md) · [Writer](WRITER.md) · [Recovery](RECOVERY.md) · [Reserve](RESERVE.md) |

### Limits

This exploratory study covers one Windows PC, one Android phone and one LAN. The selected replay stresses the player and cannot estimate how often such interruptions occur. Host packet age, browser jitter buffering and decoded queue depth have different timing boundaries. Adding their changes would be misleading. The [acoustic measurements](WIFI.md) include uncalibrated microphone processing, so an audible end-to-end improvement remains unverified.

## Cite this work

> Armin ([@0Armin](https://github.com/0Armin)). *Audio Queue Lab: Packet duration and playback under Wi-Fi stalls*. Version 0.1.0, 2026. [GitHub release](https://github.com/0Armin/audio-queue-lab/releases/tag/v0.1.0).

Use [CITATION.cff](CITATION.cff) for citation tools. Please include the version and link to the study you used. Independent replications are welcome. See the [contribution guide](CONTRIBUTING.md).

## License

Original code and build files use [Apache 2.0](LICENSE). Original reports, figures and the dataset use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where applicable. See [NOTICE](NOTICE) for attribution, scope and third-party materials.
