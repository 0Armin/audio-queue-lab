import unittest

from fixed_budget import pair_times, simulate


class BudgetTests(unittest.TestCase):
    def test_equal_input(self):
        arms, gaps = pair_times({200: 5, 201: 9, 203: 20, 204: 25, 205: 25}, 206)
        self.assertEqual(gaps, [202])
        self.assertEqual(arms, {10: [0, 4, 20, 20], 20: [4, 20]})

    def test_area_and_clipping(self):
        # 10 ms until 20 ms, 20 until 30, then capped at 24 until 40.
        result = simulate([0, 20000, 30000], 10, 24, 0, 10000, 40000)
        self.assertEqual(result['mean_ring_ms'], (10 + 20 + 24) / 3)
        self.assertEqual(result['trimmed_ms'], 6)

    def test_read_first_and_half_open_boundaries(self):
        result = simulate([40000, 44000], 10, 20, 0, 40000, 44000)
        self.assertEqual(result['missing_ms'], 4)
        self.assertEqual(result['mean_ring_ms'], 10)
        self.assertEqual(result['longest_short_reads'], 1)

    def test_warmup_and_partial_reads(self):
        result = simulate([0, 0], 10, 10, 0, 48000, 56000)
        self.assertEqual(result['trimmed_ms'], 0)
        self.assertEqual(result['missing_ms'], 6)
        self.assertEqual(result['longest_short_reads'], 2)

    def test_same_arrivals_same_outcome(self):
        a = simulate([0, 0, 50000, 50000], 10, 24, 0, 0, 80000)
        b = simulate([0, 50000], 20, 24, 0, 0, 80000)
        self.assertEqual(a, b)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            simulate([0], 20, 16, 0)


if __name__ == '__main__':
    unittest.main()
