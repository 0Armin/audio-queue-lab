# Experiment notes

## Browser experiment

Two blocks used headless Chrome 159 on Windows. The same browser sent and received Opus audio, with no microphone, video or external network hop. Each trial used a fresh connection. Only the receiver setting changed.

**The median was 30 ms in all eight trials.** The zero-target request was accepted in all four intervention trials. The observed contrast in mean trial medians was 0.000 ms. Two blocks on the same machine cannot establish equivalence across browsers or networks.

| Trial | Requested setting | Actual median | Actual P95 | Median target | Median minimum |
|---|---|---:|---:|---:|---:|
| 1 | Default | 30 ms | 40 ms | 20 ms | 20 ms |
| 2 | 0 ms | 30 ms | 30 ms | 20 ms | 20 ms |
| 3 | 0 ms | 30 ms | 30 ms | 20 ms | 20 ms |
| 4 | Default | 30 ms | 30 ms | 20 ms | 20 ms |

The [first 120 measured intervals](../data/chrome159-windows.json) show no packet loss or concealed samples. The 20 ms median minimum in this run contradicts a universal 40 ms minimum for Chromium audio. It does not explain why a different phone or browser might report 40 ms.

![Actual, target and minimum audio buffer delay over four trials](figures/trace.svg)

### Reverse-order replication

The [second 120 intervals](../data/chrome159-windows-baab.json) reversed the order to zero, default, default, zero. All four trials had a median, P95 and maximum of 30 ms. The median operating target and minimum were 20 ms throughout the four trial summaries. No lost packets or concealed samples were reported. The contrast was again 0.000 ms. This was an exploratory repeat on the same Windows computer, with other development work running during part of the block.

![Reverse-order trial traces](figures/reverse.svg)

### Repeat the experiment

1. From the repository root run `python -m http.server 8000 --bind 127.0.0.1 --directory probes/browser` and open [the local probe](http://127.0.0.1:8000/).
2. Lower the speaker volume before starting. Choose an order and press **Run study**. A quiet continuous tone plays for about 2½ minutes. Keep the tab visible.
3. Press **Save JSON**. Repeat in reverse order. Stop the local server with Ctrl+C.
4. Run `python analysis/analyze.py path/to/first.json path/to/second.json` with Python 3.10 or later. No third-party packages are needed.

Run `python analysis/analyze.py` without arguments to summarize the included data, `python analysis/plot.py` to recreate both plots and `python analysis/test_analysis.py` to check the calculations. The [methods](METHODS.md) describe the formulas, raw fields, experimental limitations and next controlled study.

## Android pilot

A separate Wi-Fi pilot tested a Samsung SM-S721B. The native path sent encoded audio through a worker and message port to a Java CELT decoder and AudioTrack. The browser metric covers the receiver jitter buffer. The native metric estimates queued PCM after decoding. **The difference between these columns cannot be interpreted as a reduction in audible delay.**

| Playback path | Packet duration | Browser median | Native median | Native underruns | Queue trims |
|---|---:|---:|---:|---:|---:|
| Browser control | 20 ms | 109.80 ms | — | — | — |
| Native | 20 ms | — | 32.21 ms | 31 | 116 |
| Native | 10 ms | — | 25.48 ms | 79 | 485 |
| Native | 5 ms | — | 23.52 ms | 90 | 699 |

The smallest queue came with the most underruns. Moving from 10 ms to 5 ms packets reduced the median queue estimate by 1.96 ms while increasing the observed underrun count from 79 to 90. Single windows cannot establish causality. No native mode achieved a median under 20 ms.

Each row summarizes one nominal 30-second tone window. The [pilot data](../data/android-pilot.csv) also includes zero-input windows and an anomalous browser transition run with a 627.28 ms median. Of the 30 transition tone rows, 28 have buffer estimates. The rows at 0.0 and 1012.9 ms have empty buffer fields and contribute nothing to the median. The browser control above was collected after restarting with browser playback selected. The native implementation and original sender are outside this dataset release. You can reproduce the pilot summaries here. Repeating the live Android trials requires a separate implementation.

## Speaker control

Can the same phone sustain small AudioTrack buffers when PCM is always available? The [standalone Android probe](../probes/android/README.md) played a generated tone through the built-in speaker. Bluetooth was disabled. The initial Bluetooth attempt was stopped before completion and excluded. No comparison of speaker and Bluetooth quality is possible.

| Active buffer | Trial numbers | Total seconds across two 15 s trials | Underruns | P95 blocking write time in each trial |
|---|---|---:|---:|---|
| 8 ms | 1, 6 | 30.001 | 0 | 4.498 / 4.480 ms |
| 12 ms | 2, 5 | 30.006 | 0 | 4.454 / 4.519 ms |
| 16 ms | 3, 4 | 30.004 | 0 | 4.520 / 4.527 ms |

All [six windows](../data/speaker-control.csv) reported low-latency mode. Active AudioFlinger snapshots showed FAST mixer tracks at each buffer size. Each window excluded two seconds of warm-up. These results establish that the isolated writer sustained an 8 ms active buffer twice on this device. They do not measure acoustic delay or demonstrate stability under streaming load.

## A playback bug hidden by underrun counts

The player intended to pause after 48 ms of uninterrupted starvation. It counted scattered empty reads across successful writes. Resetting that counter whenever PCM was available prevented premature flushes during a [controlled replay](STARVATION.md). Both conditions received the same synthetic packet schedule, including frequent 30 ms delivery stalls.

| Trial | Policy | Premature flushes | Track underruns | PCM trimmed |
|---|---|---:|---:|---:|
| 1 | Original | 14 | 11 | 655.65 ms |
| 2 | Reset on recovery | 0 | 0 | 762.02 ms |
| 3 | Reset on recovery | 0 | 0 | 789.23 ms |
| 4 | Original | 15 | 12 | 723.23 ms |

**Zero hardware underruns did not mean continuous audio.** The corrected runs still discarded roughly 5% of incoming PCM through queue trimming. The original runs also discarded an unmeasured amount when flushing the track. Total audio loss cannot be compared from trim counts alone. Run `python analysis/replay.py` to reproduce the summaries and deadline model.

## Retaining audio after stalls

In the [adaptive reserve experiment](RESERVE.md), the player kept extra PCM while delayed packets arrived in bursts. During a ten-second sequence of repeated stalls, estimated missing PCM fell from 526.5 to 37.0 ms on average, while estimated queue fill rose from 23.5 to 45.1 ms. The queue returned to about 19 ms by the final two seconds. The reserve also increased trimming during recovery. The [Java controller](../controller/BurstReserve.java), [raw timings](../data/reserve.csv) and [analysis](../analysis/reserve.py) are included.

## Live Wi-Fi and acoustic timing

In [three live UDP runs](WIFI.md), both players decoded every one of the 13,200 packets. The temporary reserve reduced estimated missing PCM time by 68–85% within runs. It also increased median queue fill by 5–13 ms. This trade-off was observed under simultaneous playback on one Samsung phone.

![Individual pulse timings for control and reserve](figures/wifi.svg)

In one acoustic run, 20 scored tones per condition had median send-to-microphone times of **147.6 ms for the control** and **151.3 ms with the reserve**. The measurement includes uncalibrated laptop microphone capture delay. The small observed difference is exploratory. The absolute numbers cannot be attributed to the phone alone.

Run `python analysis/wifi.py` to validate paired streams and summarize the three runs. Run `python analysis/wifi_plot.py` to recreate the timing chart.

## Scope of the evidence

These observations come from one Windows computer, one Android phone and one LAN. The browser, queue and acoustic measurements use different timing boundaries. Results cannot establish a universal buffer minimum or the latency of a full video streaming system.
