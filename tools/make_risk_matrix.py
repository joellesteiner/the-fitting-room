"""Build the risk tables and the risk matrix picture from the threat register (issue #6).

The register, docs/security/risk_register.csv, is the single source. This script writes:
* the register table and the two 5 by 5 matrices into docs/security/threat_model.md, between
  the BEGIN and END markers, so the document cannot disagree with the register;
* evidence/security/risk_matrix.svg, the same two matrices as a picture for the report.

Run from the repository root:  python tools/make_risk_matrix.py
Check only (exit code 1 if anything is out of date):  python tools/make_risk_matrix.py --check
Standard library only.
"""
import csv
import os
import sys
from html import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REGISTER = os.path.join(ROOT, 'docs', 'security', 'risk_register.csv')
DOCUMENT = os.path.join(ROOT, 'docs', 'security', 'threat_model.md')
PICTURE = os.path.join(ROOT, 'evidence', 'security', 'risk_matrix.svg')

LIKELIHOOD = {1: 'Rare', 2: 'Unlikely', 3: 'Possible', 4: 'Likely', 5: 'Almost certain'}
IMPACT = {1: 'Negligible', 2: 'Minor', 3: 'Moderate', 4: 'Major', 5: 'Severe'}
# Score bands for likelihood times impact. Light fills so the dark text keeps a high contrast.
BANDS = [(4, 'Low', '#cfe8d5'), (9, 'Medium', '#fbe7b0'), (16, 'High', '#f6c39a'), (25, 'Critical', '#ef9a9a')]
SCORE_FIELDS = ('likelihood_before', 'impact_before', 'likelihood_now', 'impact_now')


def read_register(path=REGISTER):
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for field in SCORE_FIELDS:
            row[field] = int(row[field])
        row['evidence'] = [item.strip() for item in row['evidence'].split(';') if item.strip()]
    return rows


def band(score):
    """Name and colour of the band a score from 1 to 25 falls in."""
    for top, name, colour in BANDS:
        if score <= top:
            return name, colour
    raise ValueError(f'Score {score} is above 25')


def register_table(rows):
    lines = ['| ID | Threat | STRIDE | OWASP or law | Flows | Before (L x I) | Now (L x I) | Status |',
             '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in rows:
        before = r['likelihood_before'] * r['impact_before']
        now = r['likelihood_now'] * r['impact_now']
        lines.append(f"| {r['id']} | {r['threat']} | {r['stride']} | {r['owasp']} | {r['flows']} | "
                     f"{r['likelihood_before']} x {r['impact_before']} = {before} {band(before)[0]} | "
                     f"{r['likelihood_now']} x {r['impact_now']} = {now} {band(now)[0]} | {r['status']} |")
    return '\n'.join(lines)


def cells(rows, when):
    """Map (likelihood, impact) to the threat IDs in that cell, for 'before' or 'now'."""
    grid = {}
    for r in rows:
        key = (r[f'likelihood_{when}'], r[f'impact_{when}'])
        grid.setdefault(key, []).append(r['id'])
    return grid


def matrix_table(rows, when):
    grid = cells(rows, when)
    lines = ['| Likelihood \\ Impact | ' + ' | '.join(f'{i} {IMPACT[i]}' for i in IMPACT) + ' |',
             '| --- |' + ' --- |' * len(IMPACT)]
    for likelihood in sorted(LIKELIHOOD, reverse=True):
        row = [', '.join(grid.get((likelihood, impact), [])) or ' ' for impact in IMPACT]
        lines.append(f'| {likelihood} {LIKELIHOOD[likelihood]} | ' + ' | '.join(row) + ' |')
    return '\n'.join(lines)


def document_block(rows):
    return '\n\n'.join(['### Threat register', register_table(rows),
                        '### Risk matrix before mitigation', matrix_table(rows, 'before'),
                        '### Risk matrix now', matrix_table(rows, 'now')])


def svg(rows):
    cell_w, cell_h, left, top, gap = 96, 58, 118, 70, 70
    panel_w = left + cell_w * 5
    width, height = panel_w * 2 + gap, top + cell_h * 5 + 70
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="Arial, Helvetica, sans-serif">',
           f'<rect width="{width}" height="{height}" fill="#ffffff"/>']
    for panel, (when, title) in enumerate((('before', 'Before mitigation'), ('now', 'Now, with mitigations'))):
        x0 = panel * (panel_w + gap)
        grid = cells(rows, when)
        out.append(f'<text x="{x0 + left}" y="28" font-size="18" font-weight="bold" fill="#1f2933">'
                   f'{title}</text>')
        for likelihood in LIKELIHOOD:
            y = top + (5 - likelihood) * cell_h
            out.append(f'<text x="{x0 + left - 8}" y="{y + cell_h / 2 + 4}" font-size="12" text-anchor="end" '
                       f'fill="#1f2933">{likelihood} {LIKELIHOOD[likelihood]}</text>')
            for impact in IMPACT:
                x = x0 + left + (impact - 1) * cell_w
                _, colour = band(likelihood * impact)
                out.append(f'<rect x="{x}" y="{y}" width="{cell_w}" height="{cell_h}" fill="{colour}" '
                           f'stroke="#ffffff" stroke-width="2"/>')
                ids = grid.get((likelihood, impact), [])
                # At most three IDs per line, so a busy cell stays readable.
                for n in range(0, len(ids), 3):
                    line_y = y + 22 + (n // 3) * 16
                    out.append(f'<text x="{x + cell_w / 2}" y="{line_y}" font-size="13" font-weight="bold" '
                               f'text-anchor="middle" fill="#1f2933">{escape(" ".join(ids[n:n + 3]))}</text>')
        for impact in IMPACT:
            x = x0 + left + (impact - 0.5) * cell_w
            out.append(f'<text x="{x}" y="{top + cell_h * 5 + 18}" font-size="12" text-anchor="middle" '
                       f'fill="#1f2933">{impact} {IMPACT[impact]}</text>')
        out.append(f'<text x="{x0 + left + cell_w * 2.5}" y="{top + cell_h * 5 + 40}" font-size="13" '
                   f'text-anchor="middle" fill="#1f2933">Impact</text>')
        out.append(f'<text x="{x0 + 14}" y="{top - 16}" font-size="13" fill="#1f2933">Likelihood</text>')
    legend_x = left
    for _, name, colour in BANDS:
        out.append(f'<rect x="{legend_x}" y="{height - 22}" width="14" height="14" fill="{colour}"/>')
        out.append(f'<text x="{legend_x + 20}" y="{height - 10}" font-size="12" fill="#1f2933">{name}</text>')
        legend_x += 100
    out.append(f'<text x="{legend_x + 20}" y="{height - 10}" font-size="12" fill="#1f2933">'
               'Score = likelihood x impact. IDs match docs/security/risk_register.csv</text>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


BEGIN = '<!-- BEGIN generated by tools/make_risk_matrix.py; edit the CSV, not this block -->'
END = '<!-- END generated -->'


def with_block(document, block):
    """Return the document with the text between the markers replaced by block."""
    start, end = document.index(BEGIN) + len(BEGIN), document.index(END)
    return document[:start] + '\n\n' + block + '\n\n' + document[end:]


def main(argv):
    rows = read_register()
    with open(DOCUMENT, encoding='utf-8') as f:
        document = f.read()
    wanted = {DOCUMENT: with_block(document, document_block(rows)), PICTURE: svg(rows)}
    stale = []
    for path, text in wanted.items():
        current = open(path, encoding='utf-8').read() if os.path.exists(path) else None
        if current != text:
            stale.append(os.path.relpath(path, ROOT))
            if '--check' not in argv:
                with open(path, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(text)
    if '--check' in argv and stale:
        print('Out of date, run python tools/make_risk_matrix.py: ' + ', '.join(stale))
        return 1
    print('Updated: ' + ', '.join(stale) if stale else 'Everything is up to date')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
