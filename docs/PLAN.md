# Research plan

**Question.** At the same buffering budget, can we reduce time spent waiting for playback without increasing interruptions?

The first release remains a record of what the phone did under two configurations. Its controller changes the trim threshold, refill target and smoothing interval with packet duration. We need separate tests for those effects. All four existing Wi-Fi recordings count as development data, including every slice and replay of them.

The [continuity pilot](CONTINUITY.md) adds development data from one receiver. Its live runs, polling analysis and simulated phases are excluded from the independent session target below.

## 1. Audit and fixed-budget control

- Check the original claims against the controller and label the timing boundaries. Preserve the published data and original model.
- Use all four recorded 10 ms arrival streams. Drop the first 200 ticks. Pair successive ticks starting at 200. If either tick is missing, omit that pair from both arms. Release the 20 ms batch on the second arrival. Keep the 10 ms arrivals at their recorded times.
- Compare absolute decoded ring limits of 20, 24, 32, 40, 48 and 64 ms with oldest-sample eviction. Disable smoothing, drift correction, pauses and adaptive reserve. Use identical 4 ms reads starting at 40, 41, 42 and 43 ms. Measure from 2 s inclusive to 21 s exclusive relative to tick 200. The last second of input guards against end effects.
- Report time-integrated ring occupancy, missing samples, discarded samples and the longest consecutive run of short reads. Preserve every phase, average phases within each recording and report each recording separately. Compare the same limit and report realized occupancy. No significance test on these four recordings.
- Check conservation, event ordering, measurement boundaries and clean regeneration. Include all existing figure generators and Java reserve assertions in verification.

**Exit condition** — A clean checkout reproduces all results and the control has hand-checkable tests. This establishes a simulation reference, not a recommended phone setting.

## 2. Compare controllers on development data

The [first comparison](BASELINE.md) covers a fixed ring and a relative-delay quantile policy. The legacy and normalized Android controller comparisons remain open.

Implement a fixed policy, the legacy controller, and an adaptive variant with the same absolute thresholds for both packet durations. Vary one feature at a time. Normalize smoothing by elapsed time using `alpha(dt) = 1 - (1 - alpha_ref)^(dt / 20 ms)`. Specify how simultaneous updates and resets work. Validate against constant and bursty synthetic inputs.

Review the original adaptive playout papers before implementing a published comparison. Record the source, equation, assumptions, adaptation to continuous audio, and test vectors. A reference algorithm that only acts at talkspurt boundaries needs an explicit adaptation. Preserve both the original and adapted descriptions.

**Exit condition** — Publish per-recording tradeoffs and freeze code, settings, outcome definitions and analysis before collecting independent validation data. No tuning on validation recordings.

## 3. Make new runs independently reproducible

Build a standalone paced sender, recording receiver and local Android replay tool. Specify timestamp units and clock domains, packet loss handling, audio route, output capacity, build versions and anonymized export format. Start with deterministic generated input. Document differences from the original private player. Run an independent clean build and a known-schedule replay before collecting data.

**Exit condition** — Another person can collect and analyze a new trace using only public instructions and tools. Keep synthetic tests separate from phone results.

## 4. Collect fresh evidence

Start with the S24 FE on the existing router. Add the A73 as a receiver when available. Test an A73 hotspot with the S24 FE separately. The A73 cannot serve as both independent receiver and hotspot in that comparison. Record idle and controlled competing traffic separately. Counterbalance order and retain failed runs with exclusion reasons.

Target at least 20 independent sessions for the primary comparison, then report coverage and uncertainty by session. Use paired differences and resample whole sessions, never individual seconds or writer phases. Set practical bounds for queue improvement and continuity before collection. If precision is poor, report an inconclusive result.

**Exit condition** — Release a frozen evaluation with per-session results and uncertainty. Keep claims limited to devices and routes tested.

## 5. Acoustic validation and publication

Measure relative speaker timing with a shared recording clock and repeat at known offsets. Report reference speaker delay, microphone processing, geometry, drift and detection errors. Relative timing alone cannot establish absolute end-to-end delay. Keep recordings private unless separately cleared.

Review licensing, citation metadata and collection instructions. Archive a versioned release after an independent reproduction. Decide on a DOI based on the usefulness of the artifact and its documented limits, regardless of which controller wins.
