"""The two primary pilot measures, defined in code so the pilot measures what the plan says (issue #38).

Both are computed from the retailer's order lines, one row per unit sold:
    order_id      the order the unit belongs to
    style         the product style, for example a jeans style code
    size          the size bought
    returned      True if the unit came back
    return_reason the retailer's own reason code, or '' if not returned

size_related_return_rate: units returned for size or fit, divided by all units sold.
bracketing_rate: orders holding two or more sizes of one style, divided by orders holding that style
at all. An order with two jeans styles counts once for each style.

Read a CSV of order lines with read_order_lines(path). Standard library only.
"""
import csv

# Reason codes that count as size or fit. The partner's codes are mapped onto these before the pilot.
SIZE_REASONS = frozenset({'too_small', 'too_large', 'fit'})


def size_related_return_rate(lines):
    lines = list(lines)
    if not lines:
        raise ValueError('No order lines')
    size_returns = sum(1 for line in lines if line['returned'] and line['return_reason'] in SIZE_REASONS)
    return size_returns / len(lines)


def bracketing_rate(lines):
    sizes_per_order_style = {}
    for line in lines:
        key = (line['order_id'], line['style'])
        sizes_per_order_style.setdefault(key, set()).add(line['size'])
    if not sizes_per_order_style:
        raise ValueError('No order lines')
    bracketed = sum(1 for sizes in sizes_per_order_style.values() if len(sizes) >= 2)
    return bracketed / len(sizes_per_order_style)


def read_order_lines(path):
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row['returned'] = row['returned'].strip().lower() == 'true'
    return rows
