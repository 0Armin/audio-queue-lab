# Android playback control

This standalone application tests the PCM writer in isolation. It has no network or microphone permission. It generates a quiet 500 Hz tone and writes the same 192-frame stereo PCM16 block at 48 kHz on a thread requesting urgent audio priority. One blocking write represents 4 ms of audio. The requested active buffers are 384, 576, 768, 768, 576 and 384 frames in that order. Each trial starts a fresh low-latency AudioTrack, warms up for 2 seconds and measures for 15 seconds.

## Reproduce

Use the Android SDK 36, a compatible JDK and Gradle installation and a test phone running API 29 or later. Run these commands from this directory. The debug build allows the shell to read the app's private CSV. Use one connected test device. Lower the volume, disconnect Bluetooth and pause other media first. Starting the activity with the run flag immediately plays the tone. Leaving the app aborts the block.

```powershell
gradle assembleDebug
adb install -r build/outputs/apk/debug/AudioQueueProbe-debug.apk
adb shell am start -S -n dev.audioqueue.probe/.Probe --ez run true --ez speaker true
# Wait for the completion message before exporting.
adb shell run-as dev.audioqueue.probe cat files/control.csv | Set-Content -Encoding ascii control.csv
```

The speaker flag requests the built-in speaker for this track and checks the routed device after warm-up. Omit it to study the current route separately. The test checks the route at both ends of each measured interval. A transient change between checks could escape detection. Do not mix Bluetooth and speaker trials into a single summary.

## Reading the CSV

- `active_frames` is the buffer size returned by the platform. `capacity_frames` is the allocation limit. Divide frames by 48 for milliseconds of audio at this rate.
- `perf_mode` and `route_type` are Android AudioTrack and AudioDeviceInfo integer values. Confirm the mixer independently using the active process row in `adb shell dumpsys media.audio_flinger`.
- `writes` counts complete blocks after warm-up. `underruns` is the change in AudioTrack's underrun count during the window.
- Write timings are in microseconds around the blocking call. They include intentional waiting for space. The P95 uses nearest rank. These are not playback latencies.
- `median_pending_frames` is the upper middle value of written frames minus playback head position sampled just after each write. This sampling favors a full buffer and excludes downstream speaker delay.

There is no network, codec, resampler, video rendering or message bridge in this control. Low underruns here do not identify which upstream component causes problems under load. A future paired comparison should add one component at a time with the same route, writer and input schedule.
