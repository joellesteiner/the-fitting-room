"""Print a requirements file with every package pinned to the oldest version it allows.

Our requirements use lower bounds such as numpy>=1.26, so pip installs the newest release.
Anyone installing on a machine that already has an older release could still end up with
the lowest version the range allows. Auditing only the newest release would miss a known flaw in that
lowest version, so CI audits both. This script turns "numpy>=1.26" into "numpy==1.26".
A line that is already pinned with == is kept as it is.

Usage: python tools/lowest_versions.py app/requirements.txt > lowest.txt
"""
import re
import sys

# A package name, then >= or ==, then a version, with nothing else on the line.
LOWER_BOUND = re.compile(r'^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:>=|==)\s*([0-9][A-Za-z0-9.]*)$')


def lowest_versions(lines):
    """Return the lines with every >= bound changed to ==, keeping == pins.

    Blank lines and comments are dropped. Any other form (no bound, an upper bound, extras,
    markers) raises ValueError, so a requirement we cannot audit stops the build instead of
    being skipped without anyone noticing.
    """
    pinned = []
    for raw in lines:
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        match = LOWER_BOUND.match(line)
        if not match:
            raise ValueError(f'Cannot find a lower bound to audit in: {line!r}')
        name, version = match.groups()
        pinned.append(f'{name}=={version}')
    return pinned


def main(argv):
    if len(argv) != 2:
        print('Usage: python tools/lowest_versions.py REQUIREMENTS_FILE', file=sys.stderr)
        return 2
    with open(argv[1], encoding='utf-8') as f:
        try:
            pinned = lowest_versions(f)
        except ValueError as error:
            print(error, file=sys.stderr)
            return 1
    print('\n'.join(pinned))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
