# How much audio should a receiver keep ready?

A short queue can reduce delay. When packets arrive in bursts, it can also run empty. We compared an adaptive jitter floor (control) with the same controller plus a temporary reserve after late arrivals (reserve).

![Playback queue under three arrival schedules](figures/model.svg)

## What the simulation suggests

For steady synthetic arrivals with 20 ms packets, the reserve and control produced identical results at an 8 ms track size. With the reserve enabled, reducing the track from 12 to 8 ms reduced mean median fill from 23.86 to 20.06 ms. Under repeated holds that difference narrowed to 1.50 ms.

At the same 8 ms setting, the reserve reduced mean missing time under repeated holds from 374.03 to 59.72 ms per 30 seconds. Mean trimmed time fell from 330.56 to 24.46 ms. Mean median fill rose from 22.00 to 43.76 ms. Even one 36 ms hold raised mean p95 fill from 21.97 to 52.46 ms. A receiver prioritizing continuity pays for it with extra queued audio.

These results motivate a short initial track with a device-side fallback. They do not establish an optimal physical buffer size. The simulator always services the writer on time, so it favors small tracks. Real devices can miss deadlines.

## Reproduce

Run `python analysis/queue_study.py` here with Python 3.10+ and JDK 17+ on PATH. It compiles into a temporary directory, checks PCM accounting and trial identities, and writes [60 group summaries](../data/model.csv) and the chart. The Java entry point accepts no argument for recorded schedules or `validation` for synthetic ones.

* **Exploration** uses six recorded Wi-Fi lanes from three runs plus four stress trials. Each input supplies packet entry and decode-ready times. These include device and decoder effects. The lanes share conditions and are correlated. We used these schedules to choose 8 ms for testing.
* **Synthetic validation** uses seeds 731–742, 10 and 20 ms packets, and three in-order delivery schedules. The steady case adds absolute Gaussian timing noise with a 1.1 ms scale. The single hold starts at 10 s. Mixed holds of 8–40 ms start randomly between 6 and 22 s with probability packet duration divided by 650 ms per packet. Synthetic processing takes 5–11% of packet duration. These scenarios are separate from selection data and share the same model assumptions.
* **Design** crosses two policies, three fixed track sizes (8, 12, 16 ms) and four writer phases (1–4 ms) on every schedule. The simulator consumes PCM in 4 ms bursts. It omits the first 2 s by packet index. There are 240 recorded-schedule replays and 1,728 synthetic replays. Phases are sensitivity checks, not independent samples.
* **Metrics** average each run's median and 95th percentile of smoothed estimated fill, plus cumulative missing and trimmed milliseconds. Missing measures unmet playback demand. Trimmed measures queued PCM discarded during catch-up. Do not add them together. Synthetic runs measure approximately 30 s after warmup. Recorded Wi-Fi runs measure about 42 s and stress runs about 30 s.

No speaker, microphone, Wi-Fi hardware or Android scheduler participates in replay. The model omits packet loss, reordering, hardware underruns, automatic track resizing and audio-route changes. It cannot infer audible delay, the cause of an individual stall or the benefit of changing routers.
