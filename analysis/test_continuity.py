"""Hand checks for write timing, cap changes and the paired gap boundary."""
import unittest
from unittest.mock import patch
from continuity import replay, stages


class ContinuityTests(unittest.TestCase):
    def test_regular(self):
        for floor in (24, 32):
            for phase in range(0, 4000, 250):
                # The initial fill can exceed the cap, even on a perfect link.
                miss, drop = replay(range(0, 500000, 10000), floor, phase)
                self.assertEqual(miss, 0)
                self.assertLessEqual(drop, 10)

    def test_reserve_after_shortfall(self):
        # First three packets fill 24 ms and discard 6. Seven 4 ms writes
        # through t=44 leave 4 ms missing. Three arrivals then fill 28 ms.
        self.assertEqual(replay([0, 10000, 20000, 44000, 44001, 44002], 24, 0), (4, 8))

    def test_thresholds(self):
        data = [dict(ingress_us=t, worker_us=w, samples=n, poll_offset_us=o)
                for t, w, n, o in [(0, 0, 0, 0), (25000, 24000, 480, -20000),
                                    (50001, 49000, 480, 30000)]]
        with patch('continuity.read', return_value=data):
            _, result = stages('auto')
        self.assertEqual(result[4:], [0, 1, '', 1, 1])


if __name__ == '__main__':
    unittest.main()
