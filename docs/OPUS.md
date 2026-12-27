# Which Opus packet duration is worth testing?

**Start with 10 ms on this laptop.** The default Windows render engine reported a 10 ms period. With aligned 10 ms delivery, reducing packets from 20 to 10 ms cuts the average wait for packet assembly by 5 ms. A further reduction to 5 ms produces two packets together. It increases packet rate without advancing that batch. This is a timing model. The actual capture and speaker paths were not measured here.

## Measurements at a fixed 128 kbps codec rate

| Packet | Packets/s | Estimated IPv4 kbps | Encode ms/s | Decode ms/s | Codec lag | Modeled mean assembly wait |
|---|---:|---:|---:|---:|---:|---:|
| 20 ms | 50 | 144 | 6.51 | 2.57 | 2.5 ms | 10 ms |
| 10 ms | 100 | 160 | 6.74 | 2.60 | 2.5 ms | 5 ms |
| 5 ms | 200 | 192 | 7.22 | 2.73 | 2.5 ms | 5 ms |

Encode and decode times are elapsed milliseconds per second of audio on a Windows laptop with an Intel Core i7-13650HX. Both operations ran locally. At 10 ms the median of run-level p95 times was 73.15 µs for encoding and 28.75 µs for decoding. These timings exclude packet transport, audio devices and Android processing.

The model assumes 40 header bytes per packet for IPv4, UDP and RTP combined. It excludes extensions, encryption overhead, other traffic and link-layer framing. At a fixed **144 kbps total** this leaves 128, 112 and 80 kbps respectively for Opus. The 5 ms choice spends 44% of this budget on the assumed headers.

## Waveform fidelity

Signal-to-noise ratio in dB after compensating for measured lag. Higher values indicate closer sample reconstruction. A phase shift or a change in spectral shape can increase sample error even when a listener barely notices it. Use these numbers to compare waveform reconstruction. We did not measure perceived quality.

| Packet and codec rate | Harmonic sweep | Filtered noise | Transients |
|---|---:|---:|---:|
| 20 ms, 128 kbps | 26.13 | 9.31 | 5.79 |
| 10 ms, 128 kbps | 26.07 | 8.24 | 3.13 |
| 5 ms, 128 kbps | 25.50 | 7.80 | 2.62 |
| 10 ms, 112 kbps | 25.06 | 7.75 | 2.78 |
| 5 ms, 80 kbps | 21.78 | 5.49 | 0.81 |
| 10 ms, 160 kbps | 27.62 | 10.75 | 6.24 |

An exploratory [10 ms sweep](../data/opus_sweep.csv) tested five rates in 16 kbps steps from 128 to 192. The first tested setting meeting the 20 ms baseline on every signal was 160 kbps, or 192 kbps including the assumed headers. The search reused the same three signals. This is a candidate for listening tests, not a general quality guarantee.

## Method and reproduction

- The [C++ benchmark](../probes/native/opus_bench.cpp) used the locally available RFC 6716 reference source, floating point, MSVC x64 with optimization, restricted low delay, constant bitrate, complexity 10, stereo 48 kHz PCM16. The library version string returned “libopus unknown”. No vendor binaries are distributed. Results from other revisions or processors can differ.
- The program generates three deterministic three-second signals in memory. It discards the first half-second, checks every decoded frame count and packet duration, and runs all six packet-size orders with alternating budget order. The [108 raw runs](../data/opus.csv) contain 31,500 measured packets. The [summary](../data/opus_summary.csv) reports medians over 18 runs per cell. Repetitions reuse the same inputs.
- A separate noise probe finds the peak correlation lag over 0–480 samples for each setting. All peaks were at 120 samples. Scores use both channels over matching input and output lengths, using 10 log10 of signal energy divided by squared error energy. A sweep point uses one run per signal. The reported lag measures sample alignment and excludes waiting to collect the input frame.
- The [Windows query](../probes/native/engine_period.cpp) only requests render endpoint metadata. The [snapshot](../data/engine_period.csv) reported 480 frames at 48 kHz for current, default, minimum and maximum periods. We did not record audio. The batching calculation rounds each packet end up to the next available chunk boundary and subtracts the packet midpoint. It assumes aligned streams and ignores polling and scheduling delays. With 5 ms delivery, 5 ms packets would instead average 2.5 ms of assembly wait.

Run `python -B analysis/opus_study.py` with Python 3.10+ to verify saved results and regenerate the summary. For new measurements, build against libopus with the Opus header directory on the include path. Example on a system with pkg-config and a C++17 compiler

```sh
c++ -O2 -std=c++17 probes/native/opus_bench.cpp $(pkg-config --cflags --libs opus) -o opus_bench
./opus_bench > opus-local.csv
./opus_bench sweep > sweep-local.csv
```

On Windows use `cl /O2 /EHsc /std:c++17 probes/native/engine_period.cpp ole32.lib` in a developer prompt and run `engine_period.exe`. To analyze a new run, use a copy of the repository and replace the corresponding CSVs under data. Save program output as plain ASCII or UTF-8. Keep compiler, library version, device and timer settings with the results.
