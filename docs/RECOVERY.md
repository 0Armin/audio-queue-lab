# Should a player shrink its output buffer?

**Decision.** Keep the current growth policy pending device measurements. A smaller output track saves a few milliseconds in quiet conditions. Both shrink rules produced extra hardware gaps in at least one held-out condition. The recorded receiver traces suggest an independent reason to investigate packet delivery.

## Where did recorded shortages occur?

The three existing [live runs](WIFI.md) sent 10 ms packets. For each of 4,200 consecutive intervals after warmup, we measured the change in missing samples on the adaptive player. The phone timestamps each packet after the socket receives it and again when the handler returns. A long receive interval means more than 20 ms between socket observations. The third column includes all such intervals, even when the sender was late too.

| Run | Long receive intervals | Share of missing PCM in those intervals | Share where receive interval exceeded 20 ms and send interval did not | Share where only handler completion interval exceeded 20 ms relative to reception |
|---|---:|---:|---:|---:|
| Initial | 97 | 73.8% | 72.5% | 0% |
| Paced silent | 53 | 91.5% | 85.7% | 0% |
| Paced audible | 15 | 51.4% | 50.9% | 6.6% |

These are shares of missing **duration**, not packet loss rates. Missing counters were sampled after handling each packet. A counter increment can reflect earlier depletion. The socket timestamp includes network transport, OS buffering and receiver scheduling. The handler timestamp includes dispatch, processing and scheduling. The data cannot isolate a router or codec. No clocks were subtracted across devices.

The cutoff matters. For the audible run the share associated with long receive intervals ranged from 86.9% at 15 ms to 30.4% at 25 ms. All classifications and both players appear in [gaps.csv](../data/gaps.csv). Categories are long send and receive intervals together, long receive alone relative to send, long handler completion without a long receive interval, and neither receive nor completion long.

## Startup and recovery simulation

We assumed a single cumulative startup count, observed at the first refill around 50 ms, without injecting a real startup stall. Counting it increases the active track from 8 to 12 ms. Ignoring it leaves 8 ms. The two paths bound the effect of this decision conditional on such a count. Its prevalence on devices is unknown.

In exploration, ignoring the count saved 3.83 ms mean estimated fill with steady arrivals and no stalls. One early 14 ms writer stall increased mean hardware gaps from 2 to 6 ms when the count was ignored. The 8 s timer reduced capacity by 4 ms after eight seconds without a hardware outage. A guard also restarted the timer when a refill found zero hardware audio remaining. Both produced additional gaps in 36 of 48 paired cases when a second 14 ms stall arrived roughly 12.5 s later.

After exploration we tested a more cautious rule on new seeds. It counts the startup event, then allows a single 4 ms reduction after 16 seconds only if the writer never missed a refill opportunity after 60 ms. In the model this means finding more than one vacant burst at refill disqualifies recovery. The rule uses simulated hardware occupancy. Its observability in real playback needs verification.

### Validation on steady packet arrivals

Values are mean cumulative hardware gap in milliseconds over approximately 30 seconds. Each column counts the startup event. Holds last 14 ms.

| Writer disturbance | Keep increases | 8 s timer | One cautious reduction |
|---|---:|---:|---:|
| None | 0 | 0 | 0 |
| Once early | 2 | 2 | 2 |
| Early and again after about 12.5 s | 3 | 6 | 3 |
| Ten holds | 4 | 11.33 | 4 |
| First hold after 24 s | 2 | 6 | 6 |
| Early and again after about 20 s | 3 | 8 | 3 |

With no stalls the cautious rule reduced mean estimated fill from 23.91 to 22.05 ms across the measurement window, and from 23.86 to 20.01 ms in the final four seconds. A first late 14 ms stall added 4 ms of hardware gap in every paired case. With ten holds the timer lowered mean PCM shortage from 59.14 to 49.24 ms while increasing hardware gap. These counters describe different failure modes.

Moving ten 14 ms holds to the decoder alone left hardware gaps at zero under the growth-only policy. Mean fill rose from 23.91 to 27.50 ms. The writer can submit padded audio while awaiting PCM. Zero hardware gaps do not establish continuous sound. Decoder holds affect only work overlapping each interval.

## Reproduction

Run `python -B analysis/gap_study.py` and `python -B analysis/recovery_study.py` with Python 3.10+ and JDK 17+ on PATH. The [full results](../data/recovery.csv) include trimmed PCM and both network schedules. The [writer model](WRITER.md) uses 20 ms packets and 4 ms playback bursts. Fill here is the arithmetic mean of smoothed packet observations. The prior writer study used run medians.

- Exploration used seeds 1201–1212 and 5,184 runs. Validation used seeds 1701–1712 and 3,744 runs. Each group pairs 12 seeds and four hardware phases. Validation shares the same simulator and assumptions. Replays are dependent sensitivity checks.
- Both steady and mixed network schedules use the same writer holds for each seed. Holds last 10 or 14 ms, one per selected 2.5 s slot with a uniform 0–1.8 s offset. Slots start at 4 s. Early, return and late use zero-based slots 0, 5 and 8. Frequent holds use all ten slots. Decoder-only holds suspend service across the same intervals.
- The model checks burst balance, capacity, zero-stall behavior and the single-reduction limit. It omits simultaneous system-wide stalls, real device resizing costs and speaker output timing.

## Next device comparison

First log the hardware counter at creation, write 12 and every increase. Record receive, handler and writer intervals separately. Then compare the original router (A) and a second phone hotspot (B) in ABBA and BAAB blocks. Keep the same sender and receiver, playback route, placement, packet schedule and workload. Use local traffic only. Record band and link configuration. For each run report missing PCM per minute, hardware gaps, late receive intervals, trimmed PCM and fill. Compare run-level paired differences and retain all trials. A difference would describe these two configurations. It would not by itself identify the router hardware as the cause.
