"""Tests for the threat register and the documents built from it (issue #6).

A threat model is only useful while it matches the code. These tests fail when the generated tables
or picture fall behind the CSV, when a row's evidence (a test or a file) no longer exists, or when the
scores or STRIDE coverage stop making sense.
"""
import ast
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import make_risk_matrix as rm  # noqa: E402

STRIDE = {'Spoofing', 'Tampering', 'Repudiation', 'Information disclosure', 'Denial of service',
          'Elevation of privilege'}
STATUSES = {'Mitigated', 'Partly mitigated', 'Accepted'}


def test_names(path):
    """Every Class::test_method defined in a Python test file, read with ast so nothing is imported."""
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        tree = ast.parse(f.read())
    names = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith('test'):
                    names.add(f'{node.name}::{item.name}')
    return names


class ThreatRegister(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = rm.read_register()
        with open(rm.DOCUMENT, encoding='utf-8') as f:
            cls.document = f.read()

    def test_ids_are_numbered_in_order(self):
        self.assertEqual([r['id'] for r in self.rows], [f'T{n}' for n in range(1, len(self.rows) + 1)])

    def test_every_stride_category_is_covered(self):
        self.assertEqual({r['stride'] for r in self.rows}, STRIDE)

    def test_scores_are_on_the_scale_and_never_rise(self):
        for r in self.rows:
            with self.subTest(threat=r['id']):
                for field in rm.SCORE_FIELDS:
                    self.assertIn(r[field], range(1, 6))
                before = r['likelihood_before'] * r['impact_before']
                now = r['likelihood_now'] * r['impact_now']
                self.assertLessEqual(now, before)
                self.assertIn(r['status'], STATUSES)
                if r['status'] == 'Mitigated':
                    self.assertLess(now, before)

    def test_every_threat_has_evidence_that_exists(self):
        for r in self.rows:
            with self.subTest(threat=r['id']):
                self.assertTrue(r['evidence'])
                for item in r['evidence']:
                    path, _, name = item.partition('::')
                    self.assertTrue(os.path.isfile(os.path.join(ROOT, path)), f'{path} is missing')
                    if name:
                        self.assertIn(name, test_names(path), f'{item} is not a test')

    def test_every_threat_is_explained_in_the_document(self):
        for r in self.rows:
            self.assertIn(f"### {r['id']} ", self.document)

    def test_document_tables_match_the_register(self):
        self.assertEqual(self.document, rm.with_block(self.document, rm.document_block(self.rows)),
                         'Run python tools/make_risk_matrix.py')

    def test_picture_matches_the_register(self):
        with open(rm.PICTURE, encoding='utf-8') as f:
            self.assertEqual(f.read(), rm.svg(self.rows), 'Run python tools/make_risk_matrix.py')


class Helpers(unittest.TestCase):
    def test_bands(self):
        self.assertEqual([rm.band(s)[0] for s in (1, 4, 5, 9, 10, 16, 20, 25)],
                         ['Low', 'Low', 'Medium', 'Medium', 'High', 'High', 'Critical', 'Critical'])

    def test_matrix_puts_each_threat_in_its_cell(self):
        rows = [{'id': 'T1', 'likelihood_now': 5, 'impact_now': 1},
                {'id': 'T2', 'likelihood_now': 5, 'impact_now': 1},
                {'id': 'T3', 'likelihood_now': 1, 'impact_now': 5}]
        lines = rm.matrix_table(rows, 'now').splitlines()
        self.assertEqual(lines[2], '| 5 Almost certain | T1, T2 |   |   |   |   |')
        self.assertEqual(lines[6], '| 1 Rare |   |   |   |   | T3 |')

    def test_block_replaces_only_the_text_between_the_markers(self):
        text = f'before\n{rm.BEGIN}\nold\n{rm.END}\nafter\n'
        self.assertEqual(rm.with_block(text, 'new'), f'before\n{rm.BEGIN}\n\nnew\n\n{rm.END}\nafter\n')


if __name__ == '__main__':
    unittest.main()
