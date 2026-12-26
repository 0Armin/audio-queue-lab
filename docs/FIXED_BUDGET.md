# What changes under a fixed queue limit?

The [phone replay](MATCHED.md) compared two player configurations. Both used the same adaptive controller, but changing packet duration changed the controller's behavior. Here we strip the model down to one ring of decoded audio and a writer that reads every 4 ms.

At the same absolute limit, 10 ms batches kept more audio queued in all 24 recording-by-limit comparisons. They also left fewer samples missing in 22 comparisons and tied in two. These results don't pick a winner at equal playback delay.

## Results

Each row averages four writer phases within each recording, then weights the four recordings equally. Ring occupancy is a time average in ms. Missing PCM is the total duration of unfilled requests during 19 seconds, in ms. The two rightmost columns count recordings.

| Ring limit (ms) | Ring, 10 ms | Ring, 20 ms | Missing, 10 ms | Missing, 20 ms | Less missing at 10 ms | Ties |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | 12.15 | 9.58 | 748.88 | 1460.50 | 4 | 0 |
| 24 | 15.83 | 12.33 | 594.25 | 839.25 | 4 | 0 |
| 32 | 23.36 | 19.58 | 419.00 | 509.75 | 4 | 0 |
| 40 | 31.05 | 27.20 | 307.12 | 365.25 | 4 | 0 |
| 48 | 38.86 | 34.93 | 213.12 | 260.50 | 3 | 1 |
| 64 | 44.18 | 41.62 | 79.50 | 108.00 | 3 | 1 |

A 20 ms batch can fill a 20 ms ring by itself. Any samples left at that instant are discarded. Two smaller batches leave the writer a chance to consume samples between arrivals. At 64 ms, one recording accounts for 107 of the 114 ms total difference in shortfalls across runs.

[Per-recording results](../data/fixed_budget.csv) | [All 192 phase runs](../data/fixed_phases.csv) | [Protocol committed before the sweep](https://github.com/0Armin/audio-queue-lab/blob/0f5ac5d/docs/PLAN.md)

## Why the phone comparison needs care

In the [original queue model](../controller/QueueReplay.java), let D denote packet duration, F the current reserve floor and H the estimated hardware fill, all in ms. The post-push goal is G = F + D − H. The trim trigger is

    C = max(D + 8, G + max(16, D))

With identical F and H, the second term is F − H + 26 for 10 ms and F − H + 40 for 20 ms. The difference is 14 ms only when that term controls both triggers. The model protects 5 ms of queued audio when trimming, so the trigger isn't a strict upper bound. The jitter and fill filters apply weights of 0.0625 and 0.06 per packet. At a steady cadence the 10 ms stream updates those filters twice as often.

The phone reports a smoothed fill estimate sampled at packet arrivals. The fixed control measures only the time average of a simulated decoded ring. Comparing their numerical values directly would mix two different measurements.

## Event model

1. Read lane 0 from all four [live recordings](../data/duration/). Use the phone's socket timestamps in microseconds, relative to tick 200. Skip ticks 0–199. Group the remaining ticks in adjacent pairs starting with 200 and 201.
2. If either tick is missing, omit both from both arms. Run 128000-0 lacks ticks 1799, 1800, 2018 and 2312. This removes four pairs, including four otherwise present ticks. The other three recordings have complete coverage after tick 199. This convention equalizes input and doesn't model real packet loss.
3. For the 10 ms arm, release each retained tick at its recorded time. For the 20 ms arm, release both ticks together at the later time. This constructs a batching comparison from the same arrivals. It cannot predict how actual 20 ms packets would travel over the network.
4. Start empty. On arrival of D ms, discard the oldest excess and set Q to min(limit, Q + D). On each read take min(Q, 4) and count the unfilled part. Reads start 40, 41, 42 or 43 ms after the origin and repeat every 4 ms. Reads precede arrivals at equal timestamps. No resampling, adaptive reserve, decode cost, track, output pauses or clock drift is simulated.
5. Score events in [2 s, 21 s). Between events Q stays constant. Sum Q times the overlap of each interval with the scoring window and divide by 19 s. The longest short-read streak counts consecutive incomplete requests, including partial reads. Its unit is reads.

Each run checks that input equals consumed plus discarded plus remaining PCM at every event. The [tests](../analysis/test_fixed_budget.py) cover missing pairs, equal-time events, clipping, warm-up, partial reads and hand-calculated occupancy.

## Reproduce

From the repository root run `python -B analysis/test_fixed_budget.py` and `python -B analysis/fixed_budget.py`. The latter regenerates both CSVs. The full `python -B verify.py` checks them in a temporary directory.

These are four development recordings reused at six limits. The 24 comparisons and 192 phase runs are correlated. The change in direction relative to the phone replay could reflect the policy, input schedules, processing costs or the different measurement windows. The [next comparison](PLAN.md) needs the same input and writer across policies and separate validation recordings.
