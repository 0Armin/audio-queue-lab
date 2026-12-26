# Packet duration and capture scheduling on Windows

**Ten milliseconds was the useful packet size on this endpoint.** Using 10 ms packets in place of 20 ms saved 5.14 ms on average under both wakeup strategies. Moving from polling to event notifications at 10 ms saved another 1.95 ms. Each 480-frame batch generated two 5 ms packets. All 2,800 measured pairs finished less than 1 ms apart.

## Reference Opus results

Measured from the packet's average source timestamp to the capture read, plus that packet's encoding time. Values in milliseconds. The last column also includes the time spent waiting for other benchmark encoders running on the same thread.

| Wakeup | Packet | Mean | Median of four block p95s | Mean with all three encoders |
|---|---:|---:|---:|---:|
| Poll | 20 | 18.36 | 19.99 | 18.55 |
| Poll | 10 | 13.22 | 14.80 | 13.41 |
| Poll | 5 | 13.14 | 17.01 | 13.37 |
| Event | 20 | 16.41 | 16.78 | 16.60 |
| Event | 10 | 11.26 | 11.46 | 11.45 |
| Event | 5 | 11.19 | 13.83 | 11.42 |

At 5 ms, the first half of each batch is older than its second half. That increases the spread of packet midpoint ages. The mean advantage over 10 ms was less than 0.1 ms, while packet rate doubled. For a fixed 128 kbps codec setting see the [bandwidth and fidelity measurements](OPUS.md).

## Scope

The probe starts a silent render stream and queries WASAPI loopback timing on the default console render endpoint. It releases each capture buffer without reading its samples. Only frame counts and timestamps schedule synthetic filtered noise into the encoders. No microphone, output audio, network transmission, or remote session is needed. The stored [timing rows](../data/capture.csv) contain relative times, frame counts, lane order and status flags. The run used the same Windows laptop and reference codec as the earlier benchmark.

The endpoint supplied 480 frames every nominal 10 ms at 48 kHz. A 20 ms packet spans two batches. Its midpoint averages their two timestamp midpoints. A 5 ms packet starts at offset 0 or 240 frames. Each lane receives the same frames, and processing order rotates across batches and blocks. For the main estimate we subtract the midpoint from the read time and add the measured encoding duration. This removes other lanes' serial work but also omits sample copying, setup and waiting behind the first 5 ms encode. Direct completion times are retained for comparison.

Each block lasts four seconds of source frames with the first 500 ms dropped. The sequence is poll, event, event, poll, repeated twice. Polling sleeps for 3 ms when empty. Event mode waits up to 25 ms for a notification before checking again. Both use a 20 ms shared-mode buffer request, a temporary 1 ms timer request and the Pro Audio multimedia scheduler profile. There are four blocks per mode. Within each one, the 175 common 20 ms source intervals pair the three packet sizes. The [block summary](../data/capture_summary.csv) reports gains against 20 ms for these paired intervals. The two wakeup modes used separate time blocks.

Packet age is a host timing metric. It does not account for codec signal lag, real source content, encryption, networking, phone scheduling, speaker delay or subjective quality. The experiment used one endpoint and short runs. Other endpoints can deliver different batch sizes.

## Reproduction

Run `python -B analysis/capture_study.py` with Python 3.10+ to regenerate the block summary from saved metadata. The analysis checks counts, frame continuity, flags after the first batch, timestamp order and independently reconstructed midpoints. It intentionally rejects traces that do not match this 480-frame design.

For a new measurement, compile [capture_study.cpp](../probes/native/capture_study.cpp) in a Windows x64 developer prompt with the same libopus setup as [opus_bench.cpp](../probes/native/opus_bench.cpp). The program runs for about 32 seconds and writes CSV to standard output. Example for a shared libopus build in cmd.exe

```bat
cl /O2 /EHsc /std:c++17 /I"path\to\opus\include" probes/native/capture_study.cpp "path\to\opus.lib"
capture_study.exe > local.csv
python -B analysis/capture_study.py local.csv
```

Use a new filename to retain the original measurement. The script writes a sibling summary file. If the device cadence differs, inspect the raw rows before adapting the analysis.
