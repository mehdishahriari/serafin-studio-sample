import unittest

from serafin_core import dims, economics, timebase as t


class TimebaseTest(unittest.TestCase):
    def test_retime_24_to_25_on_absolute_boundaries(self):
        cuts = [0, 59, 131, 143, 156, 202, 286, 357]
        self.assertEqual(t.convert_boundaries(cuts, 24, 25), [0, 61, 136, 149, 163, 210, 298, 372])

    def test_float_rates_are_refused(self):
        with self.assertRaises(t.TimebaseError):
            t.rate(29.97)
        self.assertEqual(str(t.rate('30000/1001')), '30000/1001')

    def test_spans_must_tile_without_gaps(self):
        t.check_tiling([('A', 0, 10), ('B', 10, 20)], 20)
        with self.assertRaises(t.TimebaseError):
            t.check_tiling([('A', 0, 10), ('B', 11, 20)], 20)

    def test_blender_guide_numbering(self):
        self.assertEqual(t.guide_to_zero(1), 0)
        self.assertEqual(t.zero_to_guide(0), 1)


class DimsTest(unittest.TestCase):
    def test_shared_unit(self):
        self.assertEqual(dims.parse_box('25 x 25 x 25 cm')['axes_m'], [0.25, 0.25, 0.25])

    def test_mixed_units_become_metres(self):
        self.assertEqual(dims.parse_box('1 m x 40 cm x 250 mm')['axes_m'], [1.0, 0.4, 0.25])

    def test_no_unit_means_no_size(self):
        self.assertIsNone(dims.parse_box('25 x 30')['axes_m'])


class EconomicsTest(unittest.TestCase):
    def test_estimates_and_duplicates_are_not_cost(self):
        rows = [
            {'receipt_id': 'r1', 'output': 'a', 'kind': 'charge', 'usd': 2.0, 'confirmed': True},
            {'receipt_id': 'r1', 'output': 'a', 'kind': 'charge', 'usd': 2.0, 'confirmed': True},
            {'receipt_id': 'r2', 'output': 'b', 'kind': 'charge', 'usd': 1.0, 'confirmed': True},
            {'receipt_id': 'r3', 'output': 'b', 'kind': 'refund', 'usd': 1.0, 'confirmed': True},
            {'receipt_id': 'r4', 'kind': 'estimate', 'usd': 9.0},
        ]
        out = economics.cost_per_accepted(rows, ['a'])
        self.assertEqual(out['cost_per_accepted_usd'], 2.0)
        self.assertEqual(out['duplicates_ignored'], 1)
        self.assertEqual(out['estimates_usd'], 9.0)

    def test_unknown_charge_makes_the_result_unknown(self):
        out = economics.cost_per_accepted(
            [{'receipt_id': 'r1', 'output': 'a', 'kind': 'charge', 'usd': None, 'confirmed': True}], ['a'])
        self.assertEqual(out['state'], 'unknown')
        self.assertIsNone(out['cost_per_accepted_usd'])


if __name__ == '__main__':
    unittest.main()
