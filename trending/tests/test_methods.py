"""Tests for trending methods. unittest-style so they run under pytest or unittest."""

import math
import unittest

from trending import TrendInput, available_methods, get_method
from trending.mann_kendall import mann_kendall, sens_slope


def series(counts, denominators=None):
    return TrendInput(periods=list(range(len(counts))), counts=counts,
                      denominators=denominators)


class RegistryTests(unittest.TestCase):
    def test_methods_registered(self):
        self.assertEqual(available_methods(), ['mann_kendall', 'p_chart'])

    def test_unknown_method(self):
        with self.assertRaises(KeyError):
            get_method('nope')

    def test_unknown_param_rejected(self):
        with self.assertRaises(ValueError):
            get_method('mann_kendall').evaluate(series([1] * 10), {'alpah': 0.1})


class MannKendallStatTests(unittest.TestCase):
    def test_strictly_increasing_reference_values(self):
        # n=5 strictly increasing: S=10, var=16.667, Z=9/sqrt(16.667)=2.2045,
        # two-sided p=0.0275 (matches pymannkendall.original_test).
        r = mann_kendall([1, 2, 3, 4, 5])
        self.assertEqual(r['s'], 10)
        self.assertAlmostEqual(r['var_s'], 50 / 3)
        self.assertAlmostEqual(r['z'], 2.2045, places=4)
        self.assertAlmostEqual(r['p_two_sided'], 0.0275, places=4)
        self.assertAlmostEqual(r['p_increasing'], r['p_two_sided'] / 2)

    def test_tie_correction(self):
        # S=2; var = (3*2*11 - 2*1*9)/18 = 48/18
        r = mann_kendall([1, 1, 2])
        self.assertEqual(r['s'], 2)
        self.assertAlmostEqual(r['var_s'], 48 / 18)

    def test_constant_series(self):
        r = mann_kendall([3, 3, 3, 3])
        self.assertEqual(r['s'], 0)
        self.assertEqual(r['z'], 0.0)
        self.assertEqual(r['p_two_sided'], 1.0)

    def test_sens_slope(self):
        self.assertEqual(sens_slope([0, 2, 4, 6, 8]), 2)
        # Pairwise slopes: -6, -4, -2/3, 1, 2, 8 -> median = (-2/3 + 1) / 2
        self.assertAlmostEqual(sens_slope([5, 1, 9, 3]), 1 / 6)


class MannKendallMethodTests(unittest.TestCase):
    mk = get_method('mann_kendall')

    def test_increasing_counts_signal(self):
        r = self.mk.evaluate(series([2, 3, 3, 5, 6, 8, 9, 12]))
        self.assertTrue(r.signal)
        self.assertGreater(r.stats['sens_slope'], 0)
        self.assertEqual(len(r.plot_data['trend_line']), 8)

    def test_decreasing_does_not_signal_by_default(self):
        r = self.mk.evaluate(series([12, 9, 8, 6, 5, 3, 3, 2]))
        self.assertFalse(r.signal)
        self.assertTrue(self.mk.evaluate(series([12, 9, 8, 6, 5, 3, 3, 2]),
                                         {'alternative': 'decreasing'}).signal)

    def test_uses_rates_when_denominators_present(self):
        # Counts rise but volume rises faster -> rate is falling, no signal.
        counts = [10, 12, 14, 16, 18, 20, 22, 24]
        denoms = [100, 150, 200, 260, 330, 400, 480, 560]
        self.assertTrue(self.mk.evaluate(series(counts)).signal)
        self.assertFalse(self.mk.evaluate(series(counts, denoms)).signal)

    def test_window(self):
        data = series([9, 8, 7, 6, 5, 4, 1, 2, 3, 4, 5, 6, 7])
        r = self.mk.evaluate(data, {'window': 7})
        self.assertEqual(r.stats['n'], 7)
        self.assertTrue(r.signal)

    def test_insufficient_data(self):
        r = self.mk.evaluate(series([1, 2, 3]))
        self.assertFalse(r.signal)
        self.assertIn('insufficient', r.message)


class PChartTests(unittest.TestCase):
    pc = get_method('p_chart')

    def test_spike_signals(self):
        # Baseline p-bar = 5/1000; UCL = 0.005 + 3*sqrt(0.005*0.995/1000) ~= 0.01169.
        r = self.pc.evaluate(series([5] * 10 + [20], [1000] * 11))
        self.assertTrue(r.signal)
        self.assertAlmostEqual(r.stats['p_bar'], 0.005)
        expected_ucl = 0.005 + 3 * math.sqrt(0.005 * 0.995 / 1000)
        self.assertAlmostEqual(r.plot_data['ucl'][-1], expected_ucl)
        self.assertEqual(r.stats['out_of_control_periods'], [10])

    def test_in_control(self):
        r = self.pc.evaluate(series([5, 6, 4, 5, 7, 5, 4, 6, 5, 6, 7], [1000] * 11))
        self.assertFalse(r.signal)

    def test_low_rate_does_not_signal(self):
        r = self.pc.evaluate(series([5] * 10 + [0], [1000] * 11))
        self.assertFalse(r.signal)

    def test_limits_widen_with_smaller_denominator(self):
        r = self.pc.evaluate(series([5] * 10 + [1], [1000] * 10 + [100]))
        self.assertGreater(r.plot_data['ucl'][-1], r.plot_data['ucl'][0])

    def test_explicit_baseline_and_evaluate_last(self):
        counts = [5] * 6 + [5, 5, 30]
        r = self.pc.evaluate(series(counts, [1000] * 9),
                             {'baseline_periods': 6, 'evaluate_last': 3})
        self.assertTrue(r.signal)
        self.assertEqual(r.stats['out_of_control_periods'], [8])

    def test_requires_denominators(self):
        with self.assertRaises(ValueError):
            self.pc.evaluate(series([1] * 10))

    def test_insufficient_baseline(self):
        r = self.pc.evaluate(series([5] * 4, [1000] * 4))
        self.assertFalse(r.signal)
        self.assertIn('insufficient', r.message)


class TrendInputTests(unittest.TestCase):
    def test_length_mismatch(self):
        with self.assertRaises(ValueError):
            TrendInput(periods=[1, 2], counts=[1])

    def test_nonpositive_denominator(self):
        with self.assertRaises(ValueError):
            series([1, 2], [10, 0])


if __name__ == '__main__':
    unittest.main()
