# When should a streaming player flush?

## Hypothesis

A playback loop that adds up all empty reads since startup can pause a healthy AudioTrack after several isolated network stalls. For 48 kHz audio with 192-frame writes, twelve consecutive empty reads represent a 48 ms starvation threshold. Twelve scattered empty reads do not show continuous starvation.

The baseline increments a counter on every empty read and resets it on prebuffering. The fix also resets the counter and its start time on each successful PCM read. Everything else stays the same. In pseudocode:

```text
if PCM available:
    empty_run = 0
    clear_gap_timer()
    write_pcm()
else:
    empty_run += 1
    if empty_run * burst_frames >= sample_rate * 0.048:
        pause_flush_and_rebuffer()
    else:
        write_fade_or_silence()
```

## Phone replay

The same Samsung phone ran four trials in original, fixed, fixed, original order. Each trial used a fresh Java decoder, PCM ring and AudioTrack. The synthetic stereo CELT fixture contained 60 ten-millisecond packets with 440 Hz and 660 Hz channels. The same fixture repeated in every trial. This tests scheduling and queue behavior. The repeated clip is unsuitable for evaluating sound quality.

A handler scheduled 1,700 encoded packets per trial. After 200 warm-up packets, the first three packets in each group of 50 were held until the fourth was due. That creates one scheduled 40 ms interarrival gap every 500 ms, then a catch-up burst, with no intentionally lost packets. The actual intervals can differ because of scheduling and decoding. The engine parsed the hex payloads, decoded CELT, applied queue management and resampling, and wrote 192-frame bursts. The output samples were overwritten with zero and the track volume set to zero. No network, WebView, video or acoustic recording was involved.

The primary outcome is a pause triggered before twelve consecutive empty reads. An independent counter measures the actual run length at each pause. Secondary outcomes include AudioTrack underruns, discarded PCM and estimated queue fill. This is a deliberately stressful schedule. There are only two repeats per condition. A silent track can behave differently from audible playback.

## Data

Run `python analysis/replay.py` to validate the [packet records](../data/replay.csv) and summarize trials. The packet data and analysis are public-facing materials. The instrumented integration and encoded fixture stay outside the standalone research package. The measurements can be reanalyzed here, but the live experiment requires that separate engine.

- Times in microseconds are relative to the trial schedule, except decode duration. Scheduled and actual timestamps use different clock resolutions. Compare consecutive entries when calculating gaps.
- Counters are sampled after packet handling. Subtract the last warm-up sample from the last trial sample. Render and ingress run concurrently. Events near a boundary may fall into a neighboring interval.
- Empty reads count failed burst reads. Padded frames count the missing tails of partial reads only. Trimmed frames count intentional drops during ring correction. Dividing by 48 gives milliseconds of stereo PCM discarded. Frames already queued when the track flushes are excluded. None of these measures is an audible glitch count.
- Fill is the smoothed estimate of post-push ring plus track occupancy minus half a packet. Performance mode and speaker route are sampled during replay. Bluetooth results are excluded.

## How much audio was already late?

This exploratory calculation uses the two corrected runs. For each 10 ms packet, assume ideal playout starts at its original media timestamp plus a fixed budget. Count only the prefix unavailable by its playback time, capped at 10 ms per packet. The recorded ready time is when packet handling returned. The calculation allows sample-by-sample playback and ignores Android write granularity, mixer delay, resampling, concealment and speaker hardware. The schedule and monotonic clocks differ by up to roughly one millisecond at initialization. The values are model outputs, not measured listening delay or recommended AudioTrack sizes.

| Fixed budget | Trial 2 late PCM | Trial 3 late PCM |
|---|---:|---:|
| 16 ms | 551.85 ms | 539.68 ms |
| 20 ms | 409.55 ms | 402.14 ms |
| 24 ms | 270.01 ms | 258.20 ms |
| 28 ms | 135.20 ms | 122.28 ms |
| 32 ms | 18.06 ms | 12.23 ms |
| 36 ms | 0 ms | 0 ms |

The synthetic stalls exceed the original 20 ms budget. Even instantaneous decoding would leave the first 10 ms packet of each stall entirely late under this idealized schedule, or 300 ms across 30 stalls. Tuning the decoder alone cannot eliminate that deficit. The next comparison should test an adaptive startup margin against fixed deadlines with unseen arrival traces and count dropped, concealed and flushed samples separately. Different schedules may need different margins. Do not equate this model with the engine's smoothed queue metric.
