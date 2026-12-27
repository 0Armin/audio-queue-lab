# Adaptive reserve experiment

## Findings

The temporary reserve passed the exploratory decision rule below. During repeated stalls the player traded about 22 ms of extra estimated fill for 93% less missing PCM time. The improvement did not come for free. Recovery discarded more audio, and steady-state missing PCM was slightly higher. All trials had zero reported AudioTrack underruns, pauses and short writes. Those counters alone would have hidden the differences.

| Phase | Control missing | Reserve missing | Control trimmed | Reserve trimmed | Control fill | Reserve fill |
|---|---:|---:|---:|---:|---:|---:|
| Steady, 5 s | 9.8 | 10.6 | 1.9 | 0.0 | 20.9 | 19.1 |
| Periodic, 10 s | 526.5 | 37.0 | 507.6 | 0.0 | 23.5 | 45.1 |
| Irregular, 5 s | 165.6 | 13.9 | 157.3 | 8.3 | 22.8 | 50.5 |
| Recovery, 10 s | 20.3 | 11.1 | 2.4 | 19.4 | 20.9 | 21.8 |
| Final 2 s of recovery | 4.6 | 3.8 | 0.0 | 0.0 | 21.3 | 19.3 |

Values are milliseconds. Missing and trimmed columns average two trial totals per condition. Fill averages two trial medians. Compare conditions within each row because phase lengths vary. The two reserve runs ended at 19.37 and 19.30 ms compared with steady-phase medians of 19.17 and 19.12 ms. These are queue estimates from a silent stress test. There is no measurement of acoustic delay.

![One-second summaries of queue fill, missing PCM and trimming in all four trials](figures/reserve.svg)

Regenerate the figure with `python analysis/reserve_plot.py`. Check the Java controller using `javac -d out controller/BurstReserve.java controller/ReserveTest.java` followed by `java -ea -cp out dev.audioqueue.control.ReserveTest`. Tests exercise a timestamp wrap, prolonged normal arrivals, catch-up, decay, maximum reserve and discontinuity resets.

## Decision rule

Before looking at the four phone trials, the main question is whether a temporary reserve reduces **both** starvation and intentional PCM drops during repeated stalls. Compare the sum of the two repeats per arm within each phase, with no attempt to infer population significance. Record failures and costs as well as improvements.

A candidate for broader testing should at least halve both missing PCM time and trimmed time during periodic stalls, avoid extra premature pauses, and restore the final two seconds' median queue estimate to within 5 ms of its own pre-stall median in each run. Report all four traces even if the gate fails. Treat the irregular phase as exploratory because it follows the periodic phase without resetting the controller. No claim about audible quality or end-to-end delay follows from this test.

## Intervention

The control is the player **with** the consecutive-empty-read bug fixed. Both conditions adapt to recent jitter and drift. Only B also retains headroom following bursts. Both use the same low-latency AudioTrack, Java decoder, PCM ring and 4 ms writes. A low queue estimate is valuable only if the player also delivers audio continuously.

[The controller](../controller/BurstReserve.java) compares successive packet-ready times with RTP sample spacing. It accumulates excess delivery time, allows catch-up to reduce it, and leaks 1 ms/s to tolerate clock skew. When excess reaches 8 ms it remembers the peak for 1.5 s, then decays by 6 ms/s. It raises the existing reserve floor to at least the retained peak plus a write burst, capped at 44 ms. It raises the smoothed fill target ceiling by the same increment. The player can thus retain PCM after delayed packets arrive together. It cannot retroactively repair the first missed deadline.

### When the reserve clears

The controller assumes a 48 kHz RTP clock. It resets to the base target if arrival time moves backward, the gap exceeds 120 ms, the timestamp repeats, or the unsigned RTP step exceeds 4,800 samples (100 ms). A gap of exactly 120 ms or a step of exactly 4,800 samples passes that check. The next update uses the new arrival as its reference.

A long Wi-Fi stall can therefore erase the reserve even if the stream continues. The controller cannot distinguish that case from a restart using only these two clocks. The [boundary tests](../controller/ReserveTest.java) document the current behavior. A different threshold needs a separate comparison that includes both real restarts and delayed bursts.

The periodic test repeats a stall every 500 ms, well inside the 1.5 s hold time. The reserve can stay high between stalls. The observed reduction in missing samples may not carry over to isolated stalls or to a fixed queue with the same average fill.

## Design

A single debug APK ran A, B, B, A on one Samsung SM-S721B. Output was double-muted on the phone speaker. Each run started fresh and scheduled 3,200 ten-millisecond CELT packets with a fixed input order. The first 200 packets warm up the decoder. No network, video or user audio enters this replay. Target times match across trials. Handler and decode jitter can still differ. The measurements are specific to this workload.

| Phase | Packet indices, inclusive | Delivery schedule |
|---|---|---|
| Warm-up | 0–199 | 10 ms spacing |
| Steady | 200–699 | 10 ms spacing |
| Periodic | 700–1699 | 30 ms hold every 500 ms, then catch up in order |
| Irregular | 1700–2199 | Holds of 18, 32, 14, 39, 21, 26 and 34 ms |
| Recovery | 2200–3199 | 10 ms spacing |
| Final | 3000–3199 | Last two seconds of recovery, included in that window |

## Metrics

Use `python analysis/reserve.py` to validate the [raw records](../data/reserve.csv) and regenerate phase summaries. Relative timestamps exclude device identifiers. The decoder and private test harness are outside the public analysis package.

- Missing PCM is an estimate of failed full reads times 4 ms plus partial-read padding frames divided by 48. A failed read triggering a pause is counted as a request even when no burst was written. It is not necessarily audible silence.
- Trimmed PCM is the number of source frames intentionally removed by ring correction divided by 48. Do not add this to missing time. The same interruption can cause both. Flush losses and gradual drift correction are separate.
- Counters are sampled after packet processing. Per-phase changes use the packet immediately before each window as the baseline. The concurrent writer may shift events across a boundary.
- Fill is the player's smoothed mid-packet estimate. It is neither the reserve target nor speaker delay. Summaries are medians and nearest-rank P95 across packet observations. The recorded time series is serially correlated.
- Each arm has two runs, on one route and device, with the same repeated test clip. Repeated synthetic scheduling may favor a peak-hold algorithm. The next test for generalization should use independent captured arrival patterns and separate trials that start directly with irregular bursts.
