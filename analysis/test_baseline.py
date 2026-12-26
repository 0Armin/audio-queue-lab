import unittest

from baseline import DelayCap, curve, interpolate, overlap, recorded, RUNS
from fixed_budget import simulate


class BaselineTests(unittest.TestCase):
    def test_spike_and_forgetting(self):
        estimator = DelayCap(10, .95)
        packets = [(0, 0), (10, 10), (200, 216), (510, 511),
                   (520, 520), (1020, 1020), (1200, 1212), (1530, 1530)]
        self.assertEqual([estimator.accept(m*1000, a*1000) for m, a in packets],
                         [30, 30, 30, 30, 30, 20, 20, 26])
        self.assertAlmostEqual(estimator.hist[0], 1/3)
        self.assertAlmostEqual(estimator.hist[3], 2/3)
        self.assertEqual(estimator.keep, .5)

    def test_gap_tie_reorder_and_reset(self):
        est = DelayCap(10, .95)
        for m, a in [(0, 0), (10, 10), (30, 30), (40, 52), (50, 52)]:
            self.assertEqual(est.accept(m*1000, a*1000), 30)
        self.assertIsNone(est.accept(20000, 55000))
        self.assertIsNone(est.accept(50000, 56000))
        self.assertEqual(est.peak, 12000)
        self.assertEqual(est.accept(60000, 2600000), 30)
        self.assertEqual(est.peak, 0)
        self.assertEqual(est.minima[0][1], 2540000)

    def test_strict_window_and_clock_offset(self):
        for offset in (0, 36500000):
            est = DelayCap(20, .95)
            for m in (0, 20000, 520000):
                est.accept(m, offset+m)
            self.assertEqual(est.count, 0)
            self.assertEqual(est.accept(540000, offset+540000), 24)
            self.assertEqual(est.count, 1)

    def test_cap_sequence(self):
        times = [0, 0, 10000, 20000]
        self.assertEqual(simulate(times, 10, 24, 0, 0, 60000),
                         simulate(times, 10, 24, 0, 0, 60000, caps=[24]*4))
        result = simulate(times, 10, 40, 0, 0, 40000, caps=[40, 40, 30, 20])
        self.assertEqual(result['trimmed_ms'], 20)
        self.assertEqual(result['mean_ring_ms'], 22.5)

    def test_frontier_and_intersection(self):
        ref = curve([(8, 3), (2, 8), (2, 9), (3, 8), (4, 5), (4, 5)])
        self.assertEqual(ref, [(2, 8), (4, 5), (8, 3)])
        self.assertIsNone(interpolate(ref, 9))
        self.assertEqual(overlap(ref, [(4, 4), (6, 3), (9, 1.5)])['adaptive_minus_fixed_ms'], -1)
        self.assertEqual(overlap(ref, [(6, 4), (9, 1)])['adaptive_minus_fixed_ms'], '')
        self.assertEqual(overlap(ref, [(10, 2)])['width_ms'], 0)

    def test_recorded_media_clock(self):
        arms = list(recorded(RUNS[0]))
        self.assertEqual([len(a[1]) for a in arms], [2196, 1100])
        self.assertEqual(arms[1][1][1], 20000)
        self.assertNotEqual(arms[1][2][0], arms[0][2][1])


if __name__ == '__main__':
    unittest.main()
