"""Tests for the security scanning setup (issue #24).

They check the helper that pins the oldest allowed versions, and that the CI configuration
still covers every requirements file, so a new one cannot be added without being scanned.
The YAML files are read as plain text to avoid adding a YAML library just for the tests.
"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import lowest_versions  # noqa: E402

SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', '__pycache__'}


def read(relative_path):
    with open(os.path.join(ROOT, relative_path), encoding='utf-8') as f:
        return f.read()


def requirements_files():
    """Every requirements*.txt in the repository, as paths relative to the root."""
    found = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.startswith('requirements') and name.endswith('.txt'):
                found.append(os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, '/'))
    return sorted(found)


class LowestVersionsTest(unittest.TestCase):
    def test_lower_bounds_become_exact_pins(self):
        self.assertEqual(lowest_versions.lowest_versions(['numpy>=1.26\n', 'scikit-learn >= 1.5\n']),
                         ['numpy==1.26', 'scikit-learn==1.5'])

    def test_exact_pins_are_kept(self):
        self.assertEqual(lowest_versions.lowest_versions(['bandit==1.9.4']), ['bandit==1.9.4'])

    def test_comments_and_blank_lines_are_dropped(self):
        lines = ['# scanners\n', '\n', 'pandas>=2.1  # data frames\n']
        self.assertEqual(lowest_versions.lowest_versions(lines), ['pandas==2.1'])

    def test_a_requirement_without_a_lower_bound_is_refused(self):
        # Without a lower bound there is no oldest version to audit, so the build must stop.
        for line in ('numpy', 'numpy<2', 'numpy>=1.26,<2', 'numpy~=1.26', 'scikit-learn[extra]>=1.5'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                lowest_versions.lowest_versions([line])

    def test_command_line_fails_on_a_line_it_cannot_audit(self):
        with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write('numpy\n')
        path = f.name
        self.addCleanup(os.remove, path)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(lowest_versions.main(['lowest_versions.py', path]), 1)
        self.assertIn('numpy', err.getvalue())

    def test_every_requirements_file_in_the_repository_can_be_pinned(self):
        for path in requirements_files():
            with self.subTest(path=path):
                self.assertTrue(lowest_versions.lowest_versions(read(path).splitlines()))


class ScanCoverageTest(unittest.TestCase):
    def test_the_known_requirements_files_are_found(self):
        # Guards the search itself: if it found nothing, the coverage tests below would pass vacuously.
        self.assertIn('app/requirements.txt', requirements_files())
        self.assertIn('research/backtest/requirements.txt', requirements_files())

    def test_every_requirements_file_is_audited_by_pip_audit(self):
        workflow = read('.github/workflows/security.yml')
        for path in requirements_files():
            with self.subTest(path=path):
                self.assertIn(f'- {path}\n', workflow)

    def test_every_requirements_folder_is_watched_by_dependabot(self):
        config = read('.github/dependabot.yml')
        for path in requirements_files():
            folder = '/' + os.path.dirname(path)
            with self.subTest(path=path):
                self.assertIn(f'directory: {folder}\n', config)

    def test_dependabot_watches_the_workflow_actions(self):
        self.assertIn('package-ecosystem: github-actions', read('.github/dependabot.yml'))

    def test_bandit_runs_without_skipping_any_check(self):
        workflow = read('.github/workflows/security.yml')
        self.assertIn('bandit -r app research tools', workflow)
        self.assertNotIn('--skip', workflow)
        self.assertNotIn('bandit -s', workflow)

    def test_every_workflow_only_reads_the_repository(self):
        folder = os.path.join(ROOT, '.github', 'workflows')
        for name in sorted(os.listdir(folder)):
            with self.subTest(workflow=name):
                self.assertIn('\npermissions:\n  contents: read\n', read(f'.github/workflows/{name}'))


if __name__ == '__main__':
    unittest.main()
