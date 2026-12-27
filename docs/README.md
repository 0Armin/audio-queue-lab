# From a Windows capture buffer to an Android speaker

[Project home](../README.md) · [Experiment notes](EXPERIMENTS.md) · [Reproduction guide](#reproducing-the-work) · [Data](../data/)

We started with a practical question. If a remote player feels late, where can we save time without interrupting playback? We measured the sender, the receiver and the output device separately. Each experiment below answers a different part of that question.

## Study guide

| Question | Core studies |
|---|---|
| Why can the player run short while Android keeps playing? | [Matched phone replay](MATCHED.md) · [Starvation and restarts](STARVATION.md) |
| What changes if we hold the queue limit or average fill constant? | [Fixed limits](FIXED_BUDGET.md) · [Matched occupancy](BASELINE.md) |
| Where does a temporary reserve help? | [Controlled stalls](RESERVE.md) · [Live Wi-Fi](WIFI.md) |
| What did the phone pilots show? | [Packet duration](DURATION.md) · [Listening and instrumentation](CONTINUITY.md) |

### Appendix and supporting probes

- **Measurement methods** — [Experiment notes](EXPERIMENTS.md), [WebRTC counters](METHODS.md), [Windows capture](CAPTURE.md), [Opus benchmark](OPUS.md)
- **Player models** — [Queue model](MODEL.md), [writer scheduling](WRITER.md), [capacity recovery](RECOVERY.md), [restart rules](RESTART.md), [trace checks](TRACE_CHECK.md)
- **Next experiments** — [Research plan and validation criteria](PLAN.md)

## What the numbers mean

| Measurement | Where it starts and ends | What it leaves out |
|---|---|---|
| Packet age | From the midpoint of the source samples to the capture read, plus synthetic encoding time | Network delivery and playback |
| Browser jitter buffer | Change in cumulative WebRTC jitter buffer delay divided by the change in emitted samples | The rest of the path to the speaker |
| Queue fill | Estimated duration of audio waiting in the player and output track | Downstream device processing |
| Missing PCM | Empty reads and padded tails expressed as milliseconds of decoded samples | Time spent paused while rebuilding the queue |
| Trimmed PCM | Decoded samples the player deliberately drops to catch up | Samples lost when an output track is flushed |
| Acoustic timing | From a marker sent over UDP to detection by the laptop microphone | Live capture and encoding before transmission |

Missing and trimmed counts can overlap. Adding them can double count a disruption. A pause can also make the missing count look better because the player stops asking for samples. The [trace comparison](TRACE_CHECK.md) shows where this affected the model.

## 1. How early can Windows send a packet?

On this endpoint Windows supplied 480 frames at 48 kHz per wakeup. That gives the encoder 10 ms of material at once. Cutting the packet to 5 ms still left two packets ready almost together. All 2,800 measured pairs finished less than a millisecond apart.

| Packet | Mean age with polling | Mean age with events |
|---|---:|---:|
| 20 ms | 18.36 ms | 16.41 ms |
| 10 ms | 13.22 ms | 11.26 ms |
| 5 ms | 13.14 ms | 11.19 ms |

At 10 ms, switching from polling to events saved another 1.95 ms. On a device with a different capture period the result could change. The [capture benchmark](CAPTURE.md) combines measured timestamps with synthetic encoder input. The [Opus benchmark](OPUS.md) examines CPU time, header overhead and waveform error on three generated signals. We didn't run a listening test.

## 2. What can we learn without Wi-Fi?

In a [Chrome loopback](EXPERIMENTS.md#browser-experiment), we sent Opus between peers on the same PC. We ran four trials, reversed the order and ran four more. The browser accepted the zero target but the median stayed at 30 ms. The [WebRTC methods](METHODS.md) explain the receiver counters and why this result doesn't establish a minimum across browsers.

![Receiver delay, target and minimum over the first four Chrome trials](figures/trace.svg)

On the phone we fed generated samples straight to AudioTrack. The [speaker control](EXPERIMENTS.md#speaker-control) completed all six windows without underruns. This let us test the writer separately from the decoder and network. The earlier [Android pilot](EXPERIMENTS.md#android-pilot) used different timing boundaries for native and browser playback, so we can't subtract its two medians to estimate a speedup.

## 3. What happened on live Wi-Fi?

We ran two different comparisons. The [reserve trials](WIFI.md) fed the same incoming packets to two players with different buffering policies. The [duration trials](DURATION.md) compared 10 and 20 ms streams side by side. Both designs kept the players on the same device, where they shared processing time.

For packet duration we compared median fill within each second. The median paired advantage was 4.52 ms across 88 windows. Adjacent seconds belong to the same run and share network conditions. Treating them as 88 independent trials would overstate the evidence.

[Window measurements](../data/duration/windows.csv) · [Per-run summaries](../data/duration/summary.csv) · [Arrival events](../data/duration/events.csv)

## 4. What survived a controlled replay?

We selected the live run with the biggest difference in missing samples and took its last 14 seconds of socket timing. The first two seconds served as warm-up. One muted player replayed the schedule twice per setting, reversing the order on the second pass. This let us fix the active output size and compare equal bitrates.

![Two passes per setting for queue fill, missing samples and trimming](figures/matched.svg)

At both 8 and 16 ms output sizes, shorter packets reduced the median queue and increased the shortfall. In the [follow-up](MATCHED.md#follow-up-on-the-same-phone) we changed only how much audio the player dropped when full. Keeping more samples prevented some shortages but cost 7.27 ms of extra fill. We tested the change on the same schedule that motivated it. A fresh trace would be a stronger test.

[Protocol and model comparison](MATCHED.md) · [Source timing](../data/duration/duration-176000-1/receiver.csv) · [Replay data](../data/matched/)

### Packet duration and the controller

The replay held the hardware track size fixed. The software kept different amounts of audio in reserve because the trimming rule depends on packet duration. The smoothing filters also update once per packet. See the [fixed-budget control](FIXED_BUDGET.md) for the equations, a time-weighted comparison across four recordings and the [research plan](PLAN.md) for the validation criteria.

The [recorded-lane study](BASELINE.md) reuses both live arrival streams and compares a relative-delay controller with the fixed ring at overlapping occupancy levels.

## 5. What can the player change?

The [starvation test](STARVATION.md) caught a counter that accumulated empty reads across successful writes. Twelve scattered 4 ms gaps could trigger a flush intended for 48 ms of continuous starvation. Resetting the counter after a successful read stopped those early flushes in the replay. The original flushes discarded an unknown amount of audio.

We also tried temporarily holding extra samples after a late arrival. Under periodic stalls the [reserve](RESERVE.md) reduced missing PCM by 93%. It raised median fill from 23.5 to 45.1 ms, and the player discarded more samples during recovery.

![Queue fill, missing samples and trims as the artificial stalls begin and end](figures/reserve.svg)

The following analyses use models or recorded traces. They help choose the next device test.

| Design question | What to read |
|---|---|
| How does the reserve respond to bursts? | [Queue model](MODEL.md) and [Java controller](../controller/BurstReserve.java) |
| What if the audio writer runs late? | [Writer scheduling](WRITER.md) |
| When can a larger output buffer shrink safely? | [Capacity recovery](RECOVERY.md) |
| Why do counters understate long interruptions? | [Replay checks](TRACE_CHECK.md) and [restart thresholds](RESTART.md) |

## 6. What remains unknown?

The [acoustic test](WIFI.md) included the laptop microphone and its processing delay. The [acoustic data](../data/acoustic/) contains marker scores and timing tables. We did not publish recordings. It also started after source capture and encoding. We have no calibrated estimate of end-to-end speaker delay. The phone, Windows machine and LAN each represent one setup. Repeating the replay checks consistency on one schedule, while the frequency of such stalls in ordinary use remains unknown.

A useful replication would freeze the player settings before collecting new traces, vary the phone and network independently, and record pause time alongside queue depth and sample shortfall. For an audible comparison we'd also need a calibrated capture path.

## Reproducing the work

Run these commands from the **repository root** with Python 3.10+ and JDK 17+. Individual analysis scripts can overwrite their generated tables and figures. The verifier works in a temporary copy.

| Command | Purpose |
|---|---|
| `python -B verify.py` | Run the tests and compare regenerated outputs with the checked-in files |
| `python -B analysis/analyze.py` | Summarize both Chrome blocks |
| `python -B analysis/capture_study.py` | Rebuild Windows capture summaries |
| `python -B analysis/duration_study.py` | Rebuild the live window comparisons |
| `python -B analysis/matched_study.py` | Check the replay timing and regenerate the matched results |
| `python -B analysis/fixed_budget.py` | Compare equal queue limits across four recordings |
| `python -B analysis/baseline.py` | Rebuild the occupancy comparison and policy tables |
| `python -B analysis/continuity.py` | Rebuild the live pilot, timing checks and bounded queue replays |
| `python -B analysis/overview.py` | Draw the replay, occupancy and live window figures from the summary tables |

The [analysis scripts](../analysis/) use the Python standard library. The [controller directory](../controller/) contains the Java simulation and checks. The [data directory](../data/) includes inputs and generated summaries. [Figures](figures/) are SVG files.

### Collecting new measurements

- **Browser** — Follow the [loopback procedure](EXPERIMENTS.md#repeat-the-experiment) to serve the [local page](../probes/browser/) and save JSON.
- **Android** — The [speaker probe](../probes/android/README.md) includes build instructions and generates a quiet tone. It tests the output writer alone.
- **Native benchmarks** — The [C++ sources](../probes/native/) cover [Windows capture](CAPTURE.md) and [Opus encoding](OPUS.md). The encoder tests require a separate libopus installation.

The custom streaming player, diagnostic APK and encoded samples used in the live and matched trials are outside this repository. The saved counters support reanalysis. Repeating those device trials requires a separate player harness.

[Report a replication](../CONTRIBUTING.md) · [Citation](../CITATION.cff) · [License scope](../NOTICE)
