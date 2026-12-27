package dev.audioqueue.control;

/** Standalone checks. Run with java -ea after compiling both files. */
public final class ReserveTest {
    static float feed(BurstReserve reserve, long ms, long ts) {
        return reserve.update(ms*1000000L, ts&0xffffffffL, 6, 4);
    }

    private static void checkDiscontinuities() {
        BurstReserve r = new BurstReserve();
        // Exactly 120 ms of wall time still counts as a continuous stream.
        assert feed(r, 0, 0) == 6;
        assert feed(r, 120, 480) == 44;

        // A stall just over the threshold clears the held peak even when
        // the next packet is in sequence. Subsequent bursts can rebuild it.
        assert r.update(240_000_001L, 960, 6, 4) == 6;
        assert feed(r, 250, 1440) == 6;
        assert feed(r, 290, 1920) > 33;
        assert feed(r, 590, 2400) == 6;

        // At 48 kHz, a 100 ms media step retains the peak. One more
        // sample is a discontinuity regardless of the arrival interval.
        float held = feed(r, 630, 2880);
        assert held > 33;
        assert feed(r, 640, 2880 + 4800) == held;
        assert feed(r, 650, 2880 + 4800 + 4801) == 6;

        assert feed(r, 690, 12961) > 33;
        assert feed(r, 700, 12961) == 6; // duplicate RTP timestamp
        assert feed(r, 740, 13441) > 33;
        assert feed(r, 739, 13921) == 6; // backward arrival clock
        assert feed(r, 749, 14401) == 6;
    }

    public static void main(String[] args) {
        checkDiscontinuities();
        BurstReserve r = new BurstReserve();
        // Continuous 10 ms arrivals through RTP wraparound.
        long base = 0xffffff00L;
        for(int i=0;i<1000;i++)
            assert feed(r,10L*i,base+i*480L)==6;
        // Hold one group, deliver four in order and retain the extra room.
        float peak=feed(r,10030,base+1000*480L);
        assert peak>33 && peak<=34;
        for(int i=1001;i<=1003;i++)
            assert feed(r,10030,base+i*480L)==peak;
        for(int i=1004;i<=1153;i++)
            assert feed(r,i*10L,base+i*480L)==peak;
        float last=peak;
        for(int i=1154;i<=1700;i++){
            float current=feed(r,i*10L,base+i*480L);
            assert current<=last && current>=6;
            last=current;
        }
        assert last==6;
        // Cap and reset on a discontinuity in either clock.
        assert feed(r,17100,base+1701*480L)==44;
        assert feed(r,17300,base+1702*480L)==6;
        assert feed(r,17340,base+1703*480L)>33;
        assert feed(r,17350,base+1750*480L)==6;
        assert feed(r,17390,base+1751*480L)>33;
        r.reset();
        assert feed(r,17430,base+1752*480L)==6;
        System.out.println("Reserve checks passed");
    }
}
