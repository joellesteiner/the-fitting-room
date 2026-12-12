"""Translate a size the shopper knows in one brand into a size in another brand.

How it works, in three steps:
1. Look up the waist and hip the first brand's published chart gives for the size the shopper owns.
   If the pair feels a little tight, the shopper needs a little more room than the chart value, and
   a little less if it feels loose. This is the same 2 cm rule the Levi's engine already uses.
2. Measure how far each size in the second brand's chart is from that waist and hip, in centimetres.
3. Turn the distances into a belief (probabilities that add up to 1): the closer a size, the more
   belief it gets. Recommend the top size only if it holds at least 50%, as everywhere else in the app.

The charts are read from model/brand_size_charts.csv, where every row records the page it came from.
Nothing about the shopper is stored or logged here: the measurements are worked out from public charts
for this one answer and then thrown away.
"""
import csv
import math
from pathlib import Path

from recommendation_engine import ABSTAIN_BELOW, FEEL_LABEL, percent_down

CHARTS_FILE = Path(__file__).parent / 'model' / 'brand_size_charts.csv'

# How unsure we are, in cm, about where a shopper sits on another brand's chart. About one size step:
# brands cut differently, and the backtest (ADR 0001) showed that a pair from another brand is weak
# evidence. A design choice, to be tuned with real cross brand fit reports in a pilot.
SPREAD_CM = 4.0
# The belief also has a 'none of these sizes' option, weighted as if it were a size this far away.
# So a shopper beyond the end of a chart is told so, instead of every bad option sharing 100% between them.
OUT_OF_RANGE_CM = 2 * SPREAD_CM
NONE_FITS = 'none of these sizes'


def load_charts(path=CHARTS_FILE):
    """Read the charts into {brand: {'sizes': [...], 'source': url, ...}}, keeping the file's size order."""
    charts = {}
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            brand = charts.setdefault(row['brand'], {
                'sizes': [], 'source': row['source_url'], 'accessed': row['accessed'],
                'measurement_type': row['measurement_type'], 'chart_scope': row['chart_scope']})
            brand['sizes'].append({'size': row['size'], 'waist': float(row['waist_cm']),
                                   'hip': float(row['hip_cm'])})
    return charts


CHARTS = load_charts()


def brand_list():
    """What the front end needs to offer a choice: every brand, its sizes and where the chart came from."""
    return [{'brand': name, 'sizes': [s['size'] for s in chart['sizes']], 'source': chart['source'],
             'accessed': chart['accessed'], 'chart_scope': chart['chart_scope']}
            for name, chart in CHARTS.items()]


def find_size(brand, size):
    if brand not in CHARTS:
        raise ValueError('Unknown brand')
    for row in CHARTS[brand]['sizes']:
        if row['size'] == size:
            return row
    raise ValueError(f'That size is not in the {brand} chart')


def translate(from_brand, from_size, feel, to_brand):
    """Return a recommendation, or an honest abstention, for to_brand given a size known in from_brand."""
    if not isinstance(from_brand, str) or not isinstance(to_brand, str) or not isinstance(from_size, str):
        raise ValueError('Brand and size must be text')
    if isinstance(feel, bool) or feel not in FEEL_LABEL:
        raise ValueError('Invalid saved fit feedback')
    owned = find_size(from_brand, from_size)
    if to_brand not in CHARTS:
        raise ValueError('Unknown brand')

    # Step 1. Tight (feel -2) means the shopper needs 2 cm more room than the chart value, loose means 2 cm less.
    waist, hip = owned['waist'] - feel, owned['hip'] - feel

    # Step 2. Straight line distance in cm, waist and hip counted equally.
    targets = CHARTS[to_brand]['sizes']
    distance = {t['size']: math.hypot(t['waist'] - waist, t['hip'] - hip) for t in targets}

    # Step 3. A Gaussian weight for each size, plus the 'none of these sizes' option, normalised to add up to 1.
    weights = {s: math.exp(-0.5 * (d / SPREAD_CM) ** 2) for s, d in distance.items()}
    weights[NONE_FITS] = math.exp(-0.5 * (OUT_OF_RANGE_CM / SPREAD_CM) ** 2)
    total = sum(weights.values())
    belief = {s: w / total for s, w in weights.items()}

    top = min(distance, key=distance.get)
    confidence = belief[top]
    reasons = []
    if belief[NONE_FITS] > confidence:
        reasons.append(f'Your {from_brand} {from_size} falls outside the {to_brand} size chart, '
                       f'so none of its sizes is a close match.')
    elif confidence < ABSTAIN_BELOW:
        reasons.append(f'Your {from_brand} {from_size} sits between two {to_brand} sizes: the closest holds '
                       f'only {percent_down(confidence)}% of our belief, below our 50% bar.')
    confident = not reasons
    outside = belief[NONE_FITS] > confidence

    match = next(t for t in targets if t['size'] == top)
    warnings = ['Size charts describe bodies, not finished jeans, so cut and stretch can still change the fit.']
    for name in (from_brand, to_brand):
        if CHARTS[name]['chart_scope'] != 'jeans':
            warnings.append(f'{name} publishes a general chart, not one for jeans.')
    return {
        'decision': 'recommend' if confident else 'abstain',
        'size': top, 'confidence': round(confidence, 4),
        'belief': {s: round(p, 4) for s, p in belief.items()},
        'outside_chart': outside, 'abstain_reasons': reasons,
        'from': {'brand': from_brand, 'size': from_size, 'feel': feel,
                 'chart_waist_cm': owned['waist'], 'chart_hip_cm': owned['hip']},
        'match': {'brand': to_brand, 'size': top, 'chart_waist_cm': match['waist'], 'chart_hip_cm': match['hip'],
                  'distance_cm': round(distance[top], 1)},
        'spread_cm': SPREAD_CM, 'threshold': ABSTAIN_BELOW,
        'sources': {from_brand: CHARTS[from_brand]['source'], to_brand: CHARTS[to_brand]['source']},
        'warnings': warnings,
        'method': 'Published waist and hip per size; nearest sizes in the other chart get the most belief',
    }


def example_table(from_brand="Levi's", feel=0):
    """Every size of one brand translated into every other brand, for the report and the evidence folder."""
    lines = ['| ' + from_brand + ' | ' + ' | '.join(b for b in CHARTS if b != from_brand) + ' |',
             '| --- |' + ' --- |' * (len(CHARTS) - 1)]
    for row in CHARTS[from_brand]['sizes']:
        cells = []
        for to_brand in CHARTS:
            if to_brand == from_brand:
                continue
            r = translate(from_brand, row['size'], feel, to_brand)
            pct = round(r['confidence'] * 100)
            if r['decision'] == 'recommend':
                cells.append(f"{r['size']} ({pct}%)")
            elif r['outside_chart']:
                cells.append('outside chart')
            else:
                # Rounded down, so a cell under the bar never reads 50%.
                cells.append(f"not sure ({r['size']}?, {percent_down(r['confidence'])}%)")
        lines.append(f"| {row['size']} | " + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


if __name__ == '__main__':
    print(example_table())
