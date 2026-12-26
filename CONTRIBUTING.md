# Replicating a result

Please open an issue with the question you tested, the release or commit you used, and a link to the relevant experiment. A result that disagrees with this study is useful.

- Describe the device, OS, audio route, packet duration, bitrate and output buffer. Specify where each clock starts and stops.
- Report all trials, their order, exclusions and the reason for each exclusion. Distinguish live runs from replayed traces.
- Share anonymized counters and a small reproduction script. Remove IP addresses, network names, device identifiers, private paths, credentials and recordings.
- Keep the original runs intact. Put new measurements in a separate directory and run `python -B verify.py` before submitting changes.

Only submit material you have the right to share under the [project licenses](NOTICE). Credit any existing work and explain your changes.
