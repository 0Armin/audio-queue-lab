# Packet duration on a Samsung S24 FE

**Decision.** Test 10 ms as an option before considering a default change. The shorter stream had a lower median queue estimate in 74 of 88 paired one-second windows. The median paired advantage was 4.52 ms. In one difficult run it also showed substantially more missing and discarded audio. The comparison does not establish lower audible latency.

## Four concurrent-stream trials

Both players used the adaptive reserve. The 20 ms stream always used the 128 kbps encoder setting. Results in each cell give 10 ms / 20 ms. Queue values are medians. Missing and trimmed PCM are cumulative milliseconds during 22 measured seconds per trial.

| Trial | 10 ms setting | Queue (ms) | Missing (ms) | Trimmed (ms) | Pauses | Lower queue with 10 ms |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 128 kbps | 30.95 / 37.19 | 181 / 175 | 218 / 192 | 3 / 3 | 22 of 22 |
| 2 | 128 kbps | 39.24 / 39.97 | 43 / 36 | 50 / 21 | 0 / 0 | 14 of 22 |
| 3 | 176 kbps | 47.59 / 52.28 | 795 / 257 | 786 / 223 | 1 / 0 | 17 of 22 |
| 4 | 176 kbps | 33.86 / 38.80 | 19 / 20 | 16 / 21 | 0 / 0 | 21 of 22 |

Only the first two trials used equal nominal bitrates. Packet duration also changes the controller thresholds and smoothing rate in every trial. The second pair also changes bitrate. Trial order is fixed across bitrate settings, so differences between pairs cannot be attributed to bitrate. The two lanes carry different packet counts and overhead. Each nominal second uses the median of available packet observations per lane. Windows within a trial are correlated. The median of paired differences need not equal a difference of whole-trial medians.

## Where the difficult runs differ

- Trial 1 had three pauses in each lane at the same source ticks. Both observed receive intervals of approximately 111–115 ms while corresponding sender intervals were 9.6–20.4 ms. This places the long gap between the sender's timestamp before sending and the receiver's timestamp after reading the socket. Shared network delivery, sender or receiver scheduling, and socket buffering remain possible explanations.
- In trial 3, after warmup the 10 ms lane began with a 12 ms active track and grew to 16 ms. The 20 ms lane stayed at 8 ms. The 10 ms lane registered another underrun following a pause. This is a confound for the difference in missing audio. The time series does not identify a causal role for the track increase. The other higher-bitrate run stayed at 8 ms in both lanes.
- Four 10 ms indices were absent in trial 1 after warmup. Trial 3 lacked 13 and 6 indices respectively during warmup only. An absent index can reflect loss or a late packet rejected by the in-order receiver. Every retained packet advanced its decoder count. All post-warmup observations reported the built-in speaker route, low-latency mode and no short-write errors.
- Missing time counts empty 4 ms reads and padded tails at 48 kHz. A [paused player](TRACE_CHECK.md) stops advancing this counter. Trimming counts discarded decoded samples. These measures are separate. Do not interpret them as a sum of audible gaps.

## Method and reproduction

Windows generated the same fixed-seed stereo noise for both encoders and pre-encoded it into 10 and 20 ms fullband CELT packets. A paced UDP sender scheduled each 20 ms packet alongside the second corresponding 10 ms packet, alternating their order. A foreground Android probe dispatched both streams from one socket to separate decoder and writer threads. The probes zeroed samples before writing and set each track volume to zero. There was no microphone or remote desktop session.

Each trial lasted 24 seconds with the first two excluded. Player assignment was normal, swapped, swapped, normal. Each used the same home Wi-Fi and the same phone with Bluetooth off. Two live players increase device load and may interact. The phone measurement uses direct UDP, bypassing WebRTC and browser scheduling. It does not include live capture. The separate [host capture experiment](CAPTURE.md) must not be added to this queue comparison to claim an end-to-end gain.

Run `python -B analysis/duration_study.py` with Python 3.10+ to regenerate the [trial summary](../data/duration/summary.csv), [paired windows](../data/duration/windows.csv) and [receive intervals of at least 60 ms or pause increments](../data/duration/events.csv). The four subdirectories contain relative send times and player counters. Lane 0 is 10 ms and lane 1 is 20 ms. Tick numbers identify 10 ms source intervals. The package reproduces analysis of the saved observations. The device harness and application implementation are separate.

A useful follow-up would replay the same recorded interruption pattern to one player at a time with the same initial capacity, while logging the first twelve writes after each restart. This would test the contribution of the unequal track sizes without requiring a second network.
