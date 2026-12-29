"""Print the pip-audit flags for the known vulnerabilities we have accepted for one file.

Sometimes an advisory is published before any fixed release exists. The build then fails
and nothing in our code can fix it. Rather than switching pip-audit off, we accept that one
advisory for that one requirements file, and only with a written reason, an ADR and a date
by which it must be looked at again. The exceptions live in .github/audit_exceptions.csv.

For a file with exceptions this prints, for example: --ignore-vuln CVE-2026-137940
For a file without any it prints nothing, so pip-audit runs as normal.
Once a review date has passed it prints an error and returns 1, which fails the build, so an
exception cannot be forgotten.

Usage: python tools/audit_exceptions.py research/backtest/requirements.txt
"""
import csv
import datetime
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EXCEPTIONS = os.path.join(ROOT, '.github', 'audit_exceptions.csv')
COLUMNS = ['id', 'requirements', 'package', 'review_by', 'adr', 'reason']
# Advisory IDs as pip-audit prints them, for example CVE-2026-137940, GHSA-rr9w-vmjp-9cg9, PYSEC-2024-110.
ADVISORY_ID = re.compile(r'^(CVE|GHSA|PYSEC)-[A-Za-z0-9-]+$')


def read_exceptions(path=EXCEPTIONS):
    """Return every exception as a dictionary, refusing a file with missing or unknown columns."""
    with open(path, encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f'{path} must have exactly these columns: {",".join(COLUMNS)}')
        return list(reader)


def check(row, today):
    """Raise ValueError if an exception is badly formed or past its review date."""
    if not ADVISORY_ID.match(row['id']):
        raise ValueError(f'Not an advisory ID: {row["id"]!r}')
    for column in COLUMNS:
        if not row[column].strip():
            raise ValueError(f'{row["id"]} has no {column}')
    review_by = datetime.date.fromisoformat(row['review_by'])
    if today > review_by:
        raise ValueError(f'{row["id"]} was due for review on {review_by}: check for a fixed '
                         f'release, then remove the exception or set a new date in the ADR')


def ignore_flags(requirements, rows, today):
    """Return the pip-audit flags for one requirements file, checking every row first."""
    flags = []
    for row in rows:
        check(row, today)
        if row['requirements'] == requirements:
            flags += ['--ignore-vuln', row['id']]
    return flags


def main(argv, today=None):
    if len(argv) != 2:
        print('Usage: python tools/audit_exceptions.py REQUIREMENTS_FILE', file=sys.stderr)
        return 2
    try:
        flags = ignore_flags(argv[1], read_exceptions(), today or datetime.date.today())
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(' '.join(flags))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
