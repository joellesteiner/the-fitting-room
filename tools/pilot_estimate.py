"""Build the numbers in the pilot plan from its assumptions (issue #38).

docs/pilot/assumptions.csv and docs/pilot/costs.csv are the single source. This script works out
the baseline rates, how many units the pilot needs, how long that takes, what it costs and when the
saving pays it back, and writes those tables into docs/pilot/pilot_plan.md between the BEGIN and END
markers, so the document cannot disagree with its assumptions.

Run from the repository root:  python tools/pilot_estimate.py
Check only (exit code 1 if the document is out of date):  python tools/pilot_estimate.py --check
Standard library only.
"""
import csv
import math
import os
import sys
from statistics import NormalDist

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PILOT = os.path.join(ROOT, 'docs', 'pilot')
ASSUMPTIONS = os.path.join(PILOT, 'assumptions.csv')
COSTS = os.path.join(PILOT, 'costs.csv')
DOCUMENT = os.path.join(PILOT, 'pilot_plan.md')

WEEKS_PER_MONTH = 52 / 12
VOLUMES = (5000, 10000, 20000, 40000)


def read_assumptions(path=ASSUMPTIONS):
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    return rows, {row['name']: float(row['value']) for row in rows}


def read_costs(path=COSTS):
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row['days'] = float(row['days'])
        row['pounds'] = float(row['pounds'])
    return rows


def units_per_arm(p_control, p_treatment, alpha, power):
    """Units each arm needs to tell two proportions apart (two sided test, normal approximation).

    n = (z_a * sqrt(2 * p_bar * (1 - p_bar)) + z_b * sqrt(p1 * (1 - p1) + p2 * (1 - p2)))^2 / (p1 - p2)^2
    """
    z_a = NormalDist().inv_cdf(1 - alpha / 2)
    z_b = NormalDist().inv_cdf(power)
    p_bar = (p_control + p_treatment) / 2
    spread = (z_a * math.sqrt(2 * p_bar * (1 - p_bar))
              + z_b * math.sqrt(p_control * (1 - p_control) + p_treatment * (1 - p_treatment)))
    return math.ceil(spread ** 2 / (p_control - p_treatment) ** 2)


def size_return_rate(a):
    return a['online_return_rate'] * a['size_share_of_returns']


def weeks_needed(n_per_arm, weekly_units, a):
    """Weeks of orders for both arms to reach n units through the entry point, plus the returns window."""
    triggered_a_week = weekly_units * a['tool_uptake']
    return math.ceil(2 * n_per_arm / triggered_a_week) + int(a['returns_window_weeks'])


def costed_pilot(a, costs):
    """Cost of the pilot at the costed scenario: one off items plus monthly items for its length."""
    n = units_per_arm(size_return_rate(a), size_return_rate(a) * (1 - a['reduction_mid']), a['alpha'], a['power'])
    weeks = weeks_needed(n, a['weekly_units'], a)
    months = math.ceil(weeks / WEEKS_PER_MONTH)
    lines = []
    for c in costs:
        each = c['days'] * a['day_rate'] + c['pounds']
        total = each * (months if c['kind'] == 'monthly' else 1)
        lines.append((c, each, total))
    return n, weeks, months, lines, sum(total for _, _, total in lines)


def yearly_saving(a):
    """Return handling cost avoided in a year if the tool is kept, at the midpoint effect."""
    units = a['weekly_units'] * 52 * a['tool_uptake']
    returns_avoided = units * size_return_rate(a) * a['reduction_mid']
    return returns_avoided, returns_avoided * a['jeans_price'] * a['return_cost_share']


def pct(x):
    return f'{x * 100:.1f}%'


def num(x):
    return f'{x:,.0f}'


def gbp(x):
    return f'£{x:,.0f}'


def assumptions_table(rows):
    lines = ['| Name | Value | Unit | Kind | Basis |', '| --- | --- | --- | --- | --- |']
    for r in rows:
        lines.append(f"| `{r['name']}` | {r['value']} | {r['unit']} | {r['kind']} | {r['basis']} |")
    return '\n'.join(lines)


def returns_table(a):
    p = size_return_rate(a)
    lines = [f"Baseline size related return rate: {pct(a['online_return_rate'])} of units returned times "
             f"{pct(a['size_share_of_returns'])} of returns for size or fit = **{pct(p)} of units**.",
             '',
             '| Effect (relative fall) | Control rate | Treatment rate | Units per arm | Units in total |',
             '| --- | --- | --- | --- | --- |']
    for key in ('reduction_low', 'reduction_mid', 'reduction_high'):
        q = p * (1 - a[key])
        n = units_per_arm(p, q, a['alpha'], a['power'])
        lines.append(f'| {pct(a[key])} | {pct(p)} | {pct(q)} | {num(n)} | {num(2 * n)} |')
    return '\n'.join(lines)


def dilution_line(a):
    """What the same test needs if every shopper is compared, not only those who opened the entry point."""
    p = size_return_rate(a)
    diluted = a['reduction_mid'] * a['tool_uptake']
    n = units_per_arm(p, p * (1 - diluted), a['alpha'], a['power'])
    return (f"Comparing all shoppers instead, the midpoint effect shrinks to {pct(diluted)} because only "
            f"{pct(a['tool_uptake'])} use the tool, and each arm would need **{num(n)} units**.")


def bracketing_table(a):
    p = a['baseline_bracketing_rate']
    lines = ['| Effect (relative fall) | Control rate | Treatment rate | Orders per arm | Orders in total |',
             '| --- | --- | --- | --- | --- |']
    for key in ('bracketing_reduction_small', 'bracketing_reduction_medium', 'bracketing_reduction_large'):
        q = p * (1 - a[key])
        n = units_per_arm(p, q, a['alpha'], a['power'])
        lines.append(f'| {pct(a[key])} | {pct(p)} | {pct(q)} | {num(n)} | {num(2 * n)} |')
    return '\n'.join(lines)


def duration_table(a):
    p = size_return_rate(a)
    n = units_per_arm(p, p * (1 - a['reduction_mid']), a['alpha'], a['power'])
    lines = [f"At the midpoint effect ({pct(a['reduction_mid'])}), with {pct(a['tool_uptake'])} of units "
             f"going through the entry point and a {int(a['returns_window_weeks'])} week returns window:",
             '',
             '| Women\'s jeans units a week | Through the entry point a week | Weeks in total |',
             '| --- | --- | --- |']
    for volume in VOLUMES:
        mark = ' (costed)' if volume == a['weekly_units'] else ''
        lines.append(f"| {num(volume)}{mark} | {num(volume * a['tool_uptake'])} | {weeks_needed(n, volume, a)} |")
    return '\n'.join(lines)


def cost_table(a, costs):
    n, weeks, months, lines, total = costed_pilot(a, costs)
    out = [f"Costed scenario: {num(a['weekly_units'])} units a week, so {weeks} weeks, billed as {months} months. "
           f"Day rate {gbp(a['day_rate'])}.",
           '',
           '| Item | Kind | Days | Other costs | Cost | Why |',
           '| --- | --- | --- | --- | --- | --- |']
    for c, each, cost in lines:
        days = f"{c['days']:g}" + (' a month' if c['kind'] == 'monthly' else '')
        other = gbp(c['pounds']) + (' a month' if c['kind'] == 'monthly' and c['pounds'] else '')
        out.append(f"| {c['item']} | {c['kind']} | {days} | {other} | {gbp(cost)} | {c['why']} |")
    out.append(f'| **Total** | | | | **{gbp(total)}** | |')
    return '\n'.join(out)


def payback_lines(a, costs):
    _, _, _, _, total = costed_pilot(a, costs)
    avoided, saving = yearly_saving(a)
    cost_per_return = a['jeans_price'] * a['return_cost_share']
    weeks = math.ceil(total / (saving / 52))
    return '\n'.join([
        f"* Cost of one size return: {gbp(a['jeans_price'])} times {pct(a['return_cost_share'])} = "
        f"{gbp(cost_per_return)}.",
        f"* If the tool is kept after the pilot, at {num(a['weekly_units'])} units a week and the midpoint "
        f"effect it avoids about {num(avoided)} size returns a year, worth about **{gbp(saving)} a year** in "
        'handling alone (not counting resale value or carbon).',
        f'* The pilot costs **{gbp(total)}**, so the saving pays it back in about **{weeks} weeks** of use '
        'after the pilot, if the midpoint effect holds.',
        f"* At the low effect ({pct(a['reduction_low'])}) the saving is "
        f"{gbp(saving * a['reduction_low'] / a['reduction_mid'])} a year; at the high effect "
        f"({pct(a['reduction_high'])}) it is {gbp(saving * a['reduction_high'] / a['reduction_mid'])}."])


def document_block(rows, a, costs):
    return '\n\n'.join(['### Assumptions', assumptions_table(rows),
                        '### Units needed to detect a fall in size related returns', returns_table(a),
                        dilution_line(a),
                        '### Orders needed to detect a fall in bracketing', bracketing_table(a),
                        '### How long the pilot runs', duration_table(a),
                        '### Cost of the pilot', cost_table(a, costs),
                        '### Payback', payback_lines(a, costs)])


BEGIN = '<!-- BEGIN generated by tools/pilot_estimate.py; edit the CSV files, not this block -->'
END = '<!-- END generated -->'


def with_block(document, block):
    """Return the document with the text between the markers replaced by block."""
    start, end = document.index(BEGIN) + len(BEGIN), document.index(END)
    return document[:start] + '\n\n' + block + '\n\n' + document[end:]


def main(argv):
    rows, a = read_assumptions()
    costs = read_costs()
    with open(DOCUMENT, encoding='utf-8') as f:
        document = f.read()
    wanted = with_block(document, document_block(rows, a, costs))
    if wanted == document:
        print('Everything is up to date')
        return 0
    if '--check' in argv:
        print('Out of date, run python tools/pilot_estimate.py: docs/pilot/pilot_plan.md')
        return 1
    with open(DOCUMENT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(wanted)
    print('Updated: docs/pilot/pilot_plan.md')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
