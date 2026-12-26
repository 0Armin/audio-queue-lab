package dev.audioqueue.control;

/**
 * Maintain a temporary PCM reserve after a late burst.
 * All time units are milliseconds except the monotonic nanosecond clock
 * and unsigned 48 kHz RTP sample counter. Call on the decoder thread.
 */
public final class BurstReserve {
    private long previousNs, previousTs, holdUntil;
    private double lag, peak;
    private boolean started;

    public void reset() {
        started = false;
        lag = peak = 0;
        holdUntil = 0;
    }

    public float update(long nowNs, long timestamp, float baseMs, float burstMs) {
        double elapsed = (nowNs - previousNs) * 1e-6;
        long samples = (timestamp - previousTs) & 0xffff_ffffL;
        previousNs = nowNs;
        previousTs = timestamp;
        if (!started || elapsed < 0 || elapsed > 120 || samples == 0 || samples > 4800) {
            reset();
            started = true;
            return baseMs;
        }
        // Accumulate late delivery relative to the sender, cancel it on catch-up.
        // Leak 1 ms/s so ordinary clock skew cannot fill the reserve.
        lag = Math.max(0, Math.min(40, lag + elapsed * .999 - samples / 48.0));
        if (nowNs > holdUntil) peak = Math.max(0, peak - elapsed * .006);
        if (lag >= peak && lag >= 8) {
            peak = lag;
            holdUntil = nowNs + 1_500_000_000L;
        }
        return Math.max(baseMs, (float)Math.min(44, peak + burstMs));
    }
}
