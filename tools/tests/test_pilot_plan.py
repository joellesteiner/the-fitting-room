"""Tests for the pilot plan and the numbers built into it (issue #38).

They check the sample size formula against a published value and against a simulation, and fail
when docs/pilot/pilot_plan.md falls behind its CSV files or an assumption loses its basis.
"""
import math
import os
import random
import sys
import unittest
from statistics import NormalDist

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pilot_estimate as pe  # noqa: E402

KINDS = {'source', 'assumption', 'convention'}


class SampleSize(unittest.TestCase):
    def test_matches_the_textbook_value(self):
        # 50% against 40%, 5% two sided, 80% power: 388 a group without continuity correction.
        self.assertEqual(pe.units_per_arm(0.5, 0.4, 0.05, 0.8), 388)

    def test_order_of_the_arms_does_not_matter(self):
        self.assertEqual(pe.units_per_arm(0.228, 0.2, 0.05, 0.8), pe.units_per_arm(0.2, 0.228, 0.05, 0.8))

    def test_smaller_effects_and_more_power_need_more_units(self):
        self.assertGreater(pe.units_per_arm(0.228, 0.22, 0.05, 0.8), pe.units_per_arm(0.228, 0.21, 0.05, 0.8))
        self.assertGreater(pe.units_per_arm(0.228, 0.21, 0.05, 0.9), pe.units_per_arm(0.228, 0.21, 0.05, 0.8))

    def test_simulated_power_is_about_eighty_percent(self):
        # Run the trial 2,000 times with the computed sample and count how often the test finds the effect.
        p1, p2 = 0.5, 0.4
        n = pe.units_per_arm(p1, p2, 0.05, 0.8)
        rng = random.Random(38)
        z_crit = NormalDist().inv_cdf(0.975)
        found = 0
        trials = 2000
        for _ in range(trials):
            x1 = sum(rng.random() < p1 for _ in range(n))
            x2 = sum(rng.random() < p2 for _ in range(n))
            pooled = (x1 + x2) / (2 * n)
            z = (x1 - x2) / n / math.sqrt(pooled * (1 - pooled) * 2 / n)
            found += abs(z) > z_crit
        self.assertAlmostEqual(found / trials, 0.8, delta=0.03)


class Estimates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.a = pe.read_assumptions()
        cls.costs = pe.read_costs()

    def test_weeks_cover_both_arms_and_the_returns_window(self):
        a = dict(self.a, tool_uptake=0.5, returns_window_weeks=4)
        # 1,000 units per arm, 2,000 in total, 500 a week through the entry point: 4 weeks plus 4.
        self.assertEqual(pe.weeks_needed(1000, 1000, a), 8)

    def test_monthly_costs_scale_with_the_pilot_length(self):
        _, _, months, lines, total = pe.costed_pilot(self.a, self.costs)
        for c, each, cost in lines:
            self.assertEqual(cost, each * months if c['kind'] == 'monthly' else each)
        self.assertEqual(total, sum(cost for _, _, cost in lines))

    def test_yearly_saving_follows_from_the_assumptions(self):
        a = dict(self.a, weekly_units=100, tool_uptake=0.5, online_return_rate=0.5, size_share_of_returns=0.5,
                 reduction_mid=0.1, jeans_price=40, return_cost_share=0.5)
        avoided, saving = pe.yearly_saving(a)
        # 100 x 52 x 0.5 = 2,600 units; 25% size returns = 650; 10% fewer = 65; at 20 GBP each = 1,300 GBP.
        self.assertAlmostEqual(avoided, 65)
        self.assertAlmostEqual(saving, 1300)


class PlanMatchesItsFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.a = pe.read_assumptions()
        cls.costs = pe.read_costs()
        with open(pe.DOCUMENT, encoding='utf-8') as f:
            cls.document = f.read()

    def test_document_tables_match_the_csv_files(self):
        self.assertEqual(self.document, pe.with_block(self.document, pe.document_block(self.rows, self.a, self.costs)),
                         'Run python tools/pilot_estimate.py')

    def test_every_assumption_says_where_it_comes_from(self):
        sources = self.document.split('## Sources', 1)[1]
        for r in self.rows:
            with self.subTest(assumption=r['name']):
                self.assertIn(r['kind'], KINDS)
                self.assertTrue(r['basis'].strip())
                if r['kind'] == 'source':
                    # The first word of the basis is the author, who must be in the source list.
                    self.assertIn(r['basis'].split()[0], sources)

    def test_shares_are_between_zero_and_one(self):
        for r in self.rows:
            if r['unit'].startswith('share') or 'relative' in r['unit'] or r['name'] in ('alpha', 'power'):
                with self.subTest(assumption=r['name']):
                    self.assertGreater(float(r['value']), 0)
                    self.assertLess(float(r['value']), 1)

    def test_every_cost_has_a_kind_an_amount_and_a_reason(self):
        for c in self.costs:
            with self.subTest(item=c['item']):
                self.assertIn(c['kind'], ('one off', 'monthly'))
                self.assertGreaterEqual(c['days'], 0)
                self.assertGreaterEqual(c['pounds'], 0)
                self.assertGreater(c['days'] + c['pounds'], 0)
                self.assertTrue(c['why'].strip())

    def test_the_measures_named_in_the_plan_exist_in_code(self):
        import pilot_metrics
        self.assertIn('tools/pilot_metrics.py', self.document)
        for name in ('size_related_return_rate', 'bracketing_rate'):
            self.assertTrue(callable(getattr(pilot_metrics, name)))

    def test_no_en_or_em_dashes(self):
        for name in sorted(os.listdir(pe.PILOT)):
            with self.subTest(file=name):
                with open(os.path.join(pe.PILOT, name), encoding='utf-8') as f:
                    text = f.read()
                self.assertNotIn('\u2013', text)
                self.assertNotIn('\u2014', text)


if __name__ == '__main__':
    unittest.main()
