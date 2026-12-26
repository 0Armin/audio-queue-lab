# Live LAN audio experiment

## Paired stream

A Windows sender transmitted 4,400 sequential 10 ms CELT packets over local UDP. One socket on the Samsung SM-S721B received the packets and passed each payload to two concurrent native players. They used separate Java decoder and renderer threads, stereo PCM16 at 48 kHz, and low-latency AudioTracks. Dispatch order alternated per packet. Both players included the consecutive-starvation fix. B alone enabled the temporary reserve. Both tracks stayed active. An output gate selected A, B, B, A in 11 s blocks. Each track was observed on a FAST mixer slot. The paired design controls the input while increasing CPU and mixer load compared with normal playback.

Generated pulses occurred every 100 packets. No artificial network stalls were added. There was no screen streaming, video decode, browser transport or live encoding. These measurements include thread scheduling. They cannot isolate pure network delay. Sender and receiver timestamps have different time origins. Subtract successive values within a clock only.

## Initial run

All 4,400 sequence numbers reached both decoders. This run exposed substantial sender timing variation. Despite a nominal 10 ms schedule, the median Windows send interval was 15.14 ms. Catch-up sends followed late wakeups. The 95th percentile and maximum send intervals were 16.07 and 23.68 ms. Receive intervals on the phone reached 68.82 ms. The initial result describes a combination of coarse sender pacing, network transport and receiver scheduling.

| First run after 2 s warm-up | Control | Reserve |
|---|---:|---:|
| Estimated missing PCM | 835.48 ms | 129.08 ms |
| Intentional PCM trim | 774.54 ms | 99.85 ms |
| Median estimated fill | 25.15 ms | 32.52 ms |
| P95 estimated fill | 27.11 ms | 50.62 ms |
| AudioTrack underruns | 0 | 0 |

Missing time counts failed 4 ms reads and padded sample tails. Trim counts frames deleted by the ring controller. The two can overlap and should never be summed. The smoothed fill estimate is sampled after packets. Its distribution is distinct from acoustic latency. Data files [send.csv](../data/send.csv) and [wifi.csv](../data/wifi.csv) contain relative timings and counters only.

The initial acoustic measurement was rejected because timestamps were nonmonotone at capture block boundaries. The test did not preserve microphone samples. No acoustic estimate is available from that attempt.

## Sender pacing and repeat measurements

The subsequent sender requested a 1 ms Windows timer period for the send loop and restored it afterward. The first repeat was silent and the next was audible. Each retained 4,400 of 4,400 packet indices with both decoders. Use `python analysis/wifi.py` from the study directory for detailed summaries. For each run, subtract the cumulative counts at packet 199 from those at packet 4399. Queue summaries include packet 199 as the baseline. Event times are in milliseconds. Each pair below lists control first and reserve second.

| Run | Median send interval | Receive gaps over 20 ms | Missing PCM | Trimmed PCM | Median fill |
|---|---:|---:|---:|---:|---:|
| Initial | 15.14 | 101 | 835.48 / 129.08 | 774.54 / 99.85 | 25.15 / 32.52 |
| [Paced, silent](../data/paced/) | 10.00 | 53 | 813.75 / 165.29 | 823.50 / 190.31 | 22.78 / 35.91 |
| [Paced, audible](../data/acoustic/) | 10.00 | 18 | 297.08 / 93.94 | 212.81 / 36.96 | 22.43 / 27.57 |

The reserve reduced estimated missing PCM time by 84.6%, 79.7% and 68.4%, respectively. All reported zero hardware underruns. Both players paused once during the silent paced run, where the longest receive gap was 76.6 ms. The two paced runs differed substantially even with the same sender settings. Sender timing is only one possible contributor. These were sequential, uncontrolled network observations.

## Send-to-microphone measurement

A pre-encoded 30 ms Hann-windowed sweep from 1.2 to 4.8 kHz began at each whole second of source audio. The phone played the selected track beside the Windows laptop. For each marker the sender sampled the performance counter just before sending its first packet. The detection timestamp came from the same laptop's WASAPI capture clock via the microphone. The second capture lasted 46.49 seconds. No microphone audio was retained. The [marker CSV](../data/acoustic/markers.csv) contains timing offsets and match scores only.

The detector searched for the absolute peak of normalized cross-correlation with the source sweep inside a 350 ms window. A separate window beginning 500 ms after send provided a negative control. For capture blocks with overlapping timestamps, the running maximum located the search window. The actual lag used the original timestamp of the matched sample. Reject matches with over 2 ms of timestamp deviation across the sweep or an incomplete window. This detector recovered an injected 75 ms lag in 44 synthetic windows with an artificial block overlap. That test checks software indexing and cannot calibrate microphone latency.

The acceptance cutoff was the greater of 0.15 and twice the largest negative-control peak. The maximum negative-control score was 0.29590, giving a cutoff of 0.59180. Exclude the first pulse of each 11-second block to avoid startup and gate switches. Forty of forty remaining matches passed. These markers occur at different times for A and B. They are not simultaneous acoustic pairs.

| Output | Scored tones | Median | P95 | Maximum |
|---|---:|---:|---:|---:|
| A · control | 20 | 147.64 ms | 149.95 ms | 162.60 ms |
| B · reserve | 20 | 151.28 ms | 160.92 ms | 162.37 ms |

The difference between pooled medians was +3.64 ms. Raising the cutoff to 0.80 retained 18 control and 20 reserve matches and left both medians unchanged. The four block medians were 148.20, 151.28, 151.44 and 147.62 ms. P95 is the second-highest value in each group. This is one short ABBA sequence, with no independent repeat of the acoustic measurement.

The time interval includes UDP transmission, scheduling, decode, playback, acoustic propagation and microphone capture processing. It excludes live source capture and encoding. Device and microphone processing delays have not been independently measured. Subtracting estimated queue fill from the acoustic result would not isolate any one component.

## Interpretation

This is an exploratory within-stream comparison on one phone and one LAN, using both players at once. The result cannot establish equivalence to a production streaming client, a perceptual quality rating, or a one-way network latency. Replication should vary the device, route, background load and network independently and counterbalance playback order. The analysis package contains timing data and analysis code. Repeating the live instrumented test requires the separate integration harness.
