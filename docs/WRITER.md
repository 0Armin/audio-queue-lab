# When does a smaller output buffer help?

The [first simulation](MODEL.md) assumed the writer always ran on time. This follow-up lets hardware consume 4 ms bursts independently. The practical question is whether starting at 8 ms still saves queue time once the writer occasionally runs late.

## Results

Steady packet arrivals, ten irregularly timed writer stalls per run, 20 ms packets. Each cell below gives the **8 ms start / 12 ms start** for two policies that both grow after underruns. Gap and shortage are cumulative milliseconds per approximately 30 seconds. Fill is the mean of run medians.

| Stall length | Final track (ms) | Hardware gap (ms) | Missing PCM (ms) | Estimated fill (ms) |
|---|---:|---:|---:|---:|
| None | 8 / 12 | 0 / 0 | 34.3 / 56.9 | 20.02 / 23.86 |
| 10 ms | 12 / 12 | 4 / 0 | 52.7 / 56.9 | 23.71 / 23.85 |
| 14 ms | 16 / 16 | 10 / 4 | 54.5 / 59.1 | 27.59 / 27.70 |
| 18 ms | 16 / 16 | 32 / 24 | 34.8 / 39.9 | 28.16 / 28.15 |
| 22 ms | 16 / 16 | 72 / 64 | 30.6 / 31.8 | 28.63 / 28.68 |

With no stalls the smaller start saved 3.84 ms of estimated fill. With 10 ms stalls the advantage fell to 0.14 ms. Under mixed network holds and 10 ms writer stalls the difference was 0.27 ms. The growth policy helped contain repeated hardware gaps. At 14 ms stalls, starting at 8 ms and growing reduced hardware gaps from 60 ms to 10 ms relative to fixed 8, while missing PCM rose from 7.2 to 54.5 ms. An empty hardware track can give decoded audio time to accumulate, so a lower PCM shortage alone can be misleading.

**Timing matters.** With 10 ms stalls every 2.5 seconds, stalls repeatedly hit the same point in the 4 ms hardware cycle. Only half the 8 ms starts grew, leaving a 2.01 ms mean median fill advantage. Randomizing the onset within each interval made every 8 ms start grow in this sample. The irregular schedule was added after inspecting the periodic results. This is exploratory sensitivity analysis.

## Reproduction and limits

Run `python -B analysis/writer_study.py` with Python 3.10+ and JDK 17+ on PATH. The [120 summaries](../data/writer.csv) cover 5,760 deterministic replays. The Java checks exercise isolated holds, the growth cap, output balance and equivalence to the original 8 ms model at zero stall.

- Each policy receives identical packet and writer schedules within a seed and phase. Seeds 941–952 use the earlier steady and mixed arrival generators. Four phases sample the hardware cycle. The two timing variants share their zero-stall cases. These repetitions are not independent device trials.
- Ten writer holds start at 4 s plus multiples of 2.5 s, with either zero offset or a uniform offset in [0, 1.8 s). Each run uses one hold duration from 0, 6, 10, 14, 18 and 22 ms. The decoder remains runnable. The track drains first on ties. The writer immediately refills vacant slots on waking and prepares another pending burst. Fixed capacities are 8, 12 and 16 ms. Growing tracks add 4 ms once per hardware outage up to 16 ms.
- Hardware gap counts empty output deadlines. Missing PCM estimates unavailable audio when preparing bursts, including bursts queued for later. Trimmed PCM is discarded during catch-up. The last CSV column counts seeds with a strictly smaller sum of hardware gap and PCM shortage than fixed 12 across all four phases. This exploratory tally gives both costs equal weight and excludes trimming. It cannot measure audibility.
- The model assumes bursts, instantaneous refill and independent writer stalls. It does not simulate device-specific wakeups, shared CPU contention, startup underruns, partial writes or actual speaker delay. The [isolated phone control](../data/speaker-control.csv) saw zero underruns in six 15-second windows. Blocking write durations include normal waiting for space and cannot calibrate the simulated holds.

## Next device measurement

Compare 8 and 12 ms starts with matched streams in counterbalanced order. Log the cumulative hardware count at track creation, after the first 12 writes, and at every increase, alongside missing PCM, trimmed frames, route and fill. Keep startup and steady-state counts separate. A cumulative counter first sampled after warmup can include an earlier startup event. Establish how frequently each type occurs before changing the default. No speaker-latency claim follows from these queue metrics.
