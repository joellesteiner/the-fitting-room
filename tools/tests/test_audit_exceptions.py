"""Tests for accepted pip-audit advisories (issue #34, ADR 0008).

An exception switches off one check, so these tests make sure each one is narrow (one
advisory, one requirements file), explained (a reason and an ADR that names it) and
temporary (the build fails once its review date has passed).
"""
import datetime
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import audit_exceptions  # noqa: E402

DAY = datetime.date(2027, 1, 1)


def row(**changes):
    base = {'id': 'CVE-2026-137940', 'requirements': 'research/backtest/requirements.txt',
            'package': 'pillow', 'review_by': '2027-01-31', 'adr': 'docs/adr/0008-x.md',
            'reason': 'No fixed release.'}
    base.update(changes)
    return base


def read(relative_path):
    with open(os.path.join(ROOT, relative_path), encoding='utf-8') as f:
        return f.read()


class IgnoreFlagsTest(unittest.TestCase):
    def test_flags_only_for_the_named_requirements_file(self):
        rows = [row()]
        self.assertEqual(audit_exceptions.ignore_flags('research/backtest/requirements.txt', rows, DAY),
                         ['--ignore-vuln', 'CVE-2026-137940'])
        self.assertEqual(audit_exceptions.ignore_flags('app/requirements.txt', rows, DAY), [])

    def test_the_review_date_itself_is_still_accepted(self):
        self.assertTrue(audit_exceptions.ignore_flags(
            'research/backtest/requirements.txt', [row()], datetime.date(2027, 1, 31)))

    def test_an_exception_past_its_review_date_fails_every_file(self):
        # Every job fails, not only the one the exception is for, so nobody can miss it.
        for requirements in ('research/backtest/requirements.txt', 'app/requirements.txt'):
            with self.subTest(requirements=requirements), self.assertRaises(ValueError):
                audit_exceptions.ignore_flags(requirements, [row()], datetime.date(2027, 2, 1))

    def test_an_exception_without_a_reason_or_adr_is_refused(self):
        for column in ('reason', 'adr', 'package', 'requirements'):
            with self.subTest(column=column), self.assertRaises(ValueError):
                audit_exceptions.check(row(**{column: '  '}), DAY)

    def test_only_advisory_ids_are_accepted(self):
        # A package name here would make pip-audit fail oddly, and a blank would ignore nothing.
        for bad in ('pillow', '', '--disable-pip', 'CVE 2026 1'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit_exceptions.check(row(id=bad), DAY)

    def test_a_file_with_the_wrong_columns_is_refused(self):
        with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write('id,requirements\nCVE-2026-137940,app/requirements.txt\n')
        self.addCleanup(os.remove, f.name)
        with self.assertRaises(ValueError):
            audit_exceptions.read_exceptions(f.name)

    def test_command_line_returns_1_after_the_review_date(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = audit_exceptions.main(['audit_exceptions.py', 'app/requirements.txt'],
                                         today=datetime.date(2099, 1, 1))
        self.assertEqual(code, 1)
        self.assertIn('due for review', err.getvalue())


class RecordedExceptionsTest(unittest.TestCase):
    """Checks on the real .github/audit_exceptions.csv."""

    def setUp(self):
        self.rows = audit_exceptions.read_exceptions()

    def test_every_exception_is_well_formed(self):
        # Checked against a date before any review date, so this test does not start failing
        # on its own; the workflow is what fails once a date passes.
        for item in self.rows:
            with self.subTest(id=item['id']):
                audit_exceptions.check(item, datetime.date(2026, 1, 1))

    def test_every_exception_names_a_real_requirements_file_and_package(self):
        for item in self.rows:
            with self.subTest(id=item['id']):
                path = os.path.join(ROOT, item['requirements'])
                self.assertTrue(os.path.isfile(path))
                self.assertIn(f'- {item["requirements"]}\n', read('.github/workflows/security.yml'))

    def test_every_exception_is_explained_in_its_adr(self):
        for item in self.rows:
            with self.subTest(id=item['id']):
                adr = read(item['adr'])
                self.assertIn(item['id'], adr)
                self.assertIn(item['review_by'], adr)

    def test_both_audit_steps_use_the_exceptions(self):
        workflow = read('.github/workflows/security.yml')
        self.assertEqual(workflow.count('flags=$(python tools/audit_exceptions.py'), 2)
        self.assertEqual(workflow.count('$flags\n'), 2)
        # A blanket switch would hide every future advisory, not just the accepted one.
        self.assertNotIn('--ignore-vuln ', workflow.replace('$flags', ''))
        self.assertNotIn('|| true', workflow)


if __name__ == '__main__':
    unittest.main()
