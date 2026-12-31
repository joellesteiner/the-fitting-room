"""Tests for the pilot measures in tools/pilot_metrics.py (issue #38)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pilot_metrics as pm  # noqa: E402


def line(order_id, style, size, returned=False, reason=''):
    return {'order_id': order_id, 'style': style, 'size': size, 'returned': returned, 'return_reason': reason}


class BracketingRate(unittest.TestCase):
    def test_two_sizes_of_one_style_is_bracketing(self):
        lines = [line('A', 'slim', 'W28'), line('A', 'slim', 'W29')]
        self.assertEqual(pm.bracketing_rate(lines), 1.0)

    def test_two_units_of_the_same_size_is_not_bracketing(self):
        # Buying two identical pairs is not hedging on size.
        lines = [line('A', 'slim', 'W28'), line('A', 'slim', 'W28')]
        self.assertEqual(pm.bracketing_rate(lines), 0.0)

    def test_different_styles_in_one_order_are_not_bracketing(self):
        lines = [line('A', 'slim', 'W28'), line('A', 'straight', 'W29')]
        self.assertEqual(pm.bracketing_rate(lines), 0.0)

    def test_rate_is_per_order_and_style(self):
        lines = [line('A', 'slim', 'W28'), line('A', 'slim', 'W29'), line('A', 'slim', 'W30'),
                 line('B', 'slim', 'W28'),
                 line('C', 'straight', 'W27'), line('C', 'straight', 'W28'),
                 line('D', 'straight', 'W27')]
        # Order and style pairs: A slim (bracketed), B slim, C straight (bracketed), D straight.
        self.assertEqual(pm.bracketing_rate(lines), 0.5)

    def test_no_lines_is_an_error_not_zero(self):
        with self.assertRaises(ValueError):
            pm.bracketing_rate([])


class SizeRelatedReturnRate(unittest.TestCase):
    def test_only_size_and_fit_reasons_count(self):
        lines = [line('A', 'slim', 'W28', True, 'too_small'),
                 line('A', 'slim', 'W29', True, 'fit'),
                 line('B', 'slim', 'W28', True, 'changed_mind'),
                 line('C', 'slim', 'W30')]
        self.assertEqual(pm.size_related_return_rate(lines), 0.5)

    def test_a_reason_on_a_kept_unit_is_ignored(self):
        lines = [line('A', 'slim', 'W28', False, 'too_small'), line('B', 'slim', 'W28')]
        self.assertEqual(pm.size_related_return_rate(lines), 0.0)

    def test_no_lines_is_an_error_not_zero(self):
        with self.assertRaises(ValueError):
            pm.size_related_return_rate([])


class ReadOrderLines(unittest.TestCase):
    def test_reads_a_csv_and_both_rates_follow(self):
        text = ('order_id,style,size,returned,return_reason\n'
                'A,slim,W28,True,too_large\n'
                'A,slim,W29,false,\n'
                'B,slim,W28,FALSE,\n'
                'C,slim,W30,true,changed_mind\n')
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'lines.csv')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
            lines = pm.read_order_lines(path)
        self.assertIs(lines[0]['returned'], True)
        self.assertIs(lines[1]['returned'], False)
        self.assertEqual(pm.size_related_return_rate(lines), 0.25)
        self.assertAlmostEqual(pm.bracketing_rate(lines), 1 / 3)


if __name__ == '__main__':
    unittest.main()
