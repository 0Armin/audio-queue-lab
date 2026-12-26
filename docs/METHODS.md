# Methods and limits

## Experiment 1 · Browser receiver control

**Question.** On an otherwise idle audio-only loopback, how does setting `RTCRtpReceiver.jitterBufferTarget = 0` affect the time audio spends in the receiver jitter buffer?

The intervention changes one property. A leaves the receiver at its default. B sets the property to zero and checks its readback before answering. The experiment leaves the legacy playout delay hint alone. A new peer pair and a new 48 kHz Web Audio context are created for every trial. The browser negotiates Opus. A 440 Hz oscillator at gain 0.006 drives the sender. The receiver plays through an audio element. There is no microphone, video, external signaling service or configured ICE server.

The default block is ABBA. BAAB is available for a counterbalanced repeat. Each trial discards five seconds after playback starts and samples 30 consecutive intervals of approximately one second each. Intervals use the actual stats timestamps. The probe aborts on a hidden tab, missing packets, changed inbound stream, stalled output or a rejected zero setting. Optional unavailable counters are null. Save successful runs separately and keep a log of unsuccessful attempts.

### Outcome

For consecutive reports, divide the change in cumulative jitter buffer delay in seconds by the change in emitted audio sample count, then multiply by 1,000. Repeat with cumulative target and minimum delays. This gives sample-weighted means within each interval. For each trial report the median, nearest-rank P95 and maximum of those interval means. These summaries can miss brief spikes. The descriptive contrast is mean trial median for B minus mean trial median for A, in milliseconds. One block gives only two trials per condition. Adjacent seconds share receiver state and cannot serve as independent replicates.

The property readback records a request. The target counter records the receiver's operating target. The minimum counter is a receiver estimate under current conditions. None measures time from sound generation to speaker output. Interpret the counters using the [WebRTC receiver specification](https://www.w3.org/TR/webrtc/#dom-rtcrtpreceiver-jitterbuffertarget) and [WebRTC stats definitions](https://www.w3.org/TR/webrtc-stats/#dom-rtcinboundrtpstreamstats-jitterbufferdelay).

### Replication

Record OS, browser build, headless or foreground, audio route, power mode and concurrent load separately. Use an ordinary visible tab for interactive repeats. Run both orders on each device. Store the JSON before restarting. The page exports only experiment settings and numeric media counters. It omits network addresses, device IDs and session descriptions. Use the same browser build and route across conditions. Avoid changing volume during a block. Headless results cannot establish what a listener heard.

## Experiment 2 · Existing Android pilot

This historical dataset comes from one Samsung SM-S721B running Android 17 and WebView 161 on Wi-Fi. An experimental debug app received audio alongside live video. A speed compilation request preceded the full run. Each mode had a nominal 30 seconds of test tones followed by 15 seconds of digital zeros. Loopback mixing could include unrelated system audio. No audio recordings are distributed.

The browser path uses interval delay counters. The native path diverts encoded Opus frames before browser playback, decodes CELT in Java and writes stereo PCM to AudioTrack. The native metric is an exponential average of queued ring and track frames converted to milliseconds with a half-packet adjustment, floored by the instantaneous track queue. It excludes time before the app receives packets and downstream hardware delay. The Android mixer reported active FAST tracks with 192-frame bursts at 48 kHz. The evidence supports a FastMixer path. There was no MMAP test.

Two 20 ms conditions shared the original sender. The 10 and 5 ms conditions used a second sender with event-driven capture and modified packet scheduling. A 10 ms capture tick can deliver two 5 ms packets in a burst. The comparisons confound packet duration, capture behavior, sender implementation, trial order and changing network conditions. The browser control was repeated after the initial run switched playback paths and overlapped other work. Both observations are retained. The extreme first run remains unexplained.

### Data dictionary

- `data/android-pilot.csv` contains only selected timing columns. Each unique path, frame duration and stimulus identifies one window. Times restart at the first sample in each window. Blank fields are unavailable. The transition run has two missing tone delay intervals.
- `buffer_ms` is the path-specific metric above. `decode_us_ema` is a smoothed native decode time. Hardware underruns, soft rebuffer events and trims are cumulative counters. Subtract the first observed value from the last within a window. Trims count events, and their duration is unknown. A blank underrun count must never be treated as zero.
- For browser exports, `emitted`, `packets`, `lost` and `concealed` are interval deltas. Delay fields are milliseconds. Null optional values indicate an unsupported measurement.

## Next controlled study

Use one sender and hold capture, 20 ms packetization, codec bitrate, video load, audio route and network conditions fixed. Randomize playback order within paired sessions on at least two phone models. Repeat on separate days. Keep raw counters for stalls, concealed samples, lost packets and discarded PCM duration. Use a shared recording clock to capture a reference impulse and speaker response, calibrate the recording path and report onset differences. Prespecify how false detections and missed impulses will be handled. Estimate uncertainty across independent paired sessions. Test smaller packets separately after establishing continuity. A lower queue estimate alone cannot establish a listening improvement.
