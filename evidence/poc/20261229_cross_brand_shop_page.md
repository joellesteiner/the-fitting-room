# Cross brand sizing on the shop page (issue #36)

**Date:** 29 December 2026
**Made with:** `python server.py` and a headless Chromium browser, driven by keyboard

## The answers

All for a Levi's W28 that feels just right, except the last.

| Asked for | Answer on the page |
| --- | --- |
| Mango | UK 10 (M), 68% likely, going by the size charts |
| Next | Not sure: the closest holds only 45%. The two closest are UK 12 and UK 10 |
| ASOS Design Curve | Outside the size chart |
| Levi's, from a Mango UK 10 that feels a little tight | Not sure: the closest holds only 32%. The two closest are W29 and W30 |

These match the server's own table in `20261130_cross_brand_examples.md`.

![A confident answer](20261229_cross_brand_confident.png)
![A not sure answer](20261229_cross_brand_not_sure.png)

## What the page sends

```
POST /api/translate
{"from_brand":"Levi's","from_size":"W28","feel":0,"to_brand":"Mango"}
```

Four fields and nothing about the shopper's body. After four questions, browser storage was still empty. The log line for each question holds the route and `brand_recommend` or `brand_abstain`, not the brand or size.

## Checks

| Check | Result |
| --- | --- |
| axe, WCAG 2 A and AA, 6 screens at 1440 pixels and 6 at 390 pixels | No violations after the fix below |
| Sideways scrolling at 320, 375, 480, 768, 1024 and 1440 pixels, page and panel | None |
| Opened with Enter, answered with Enter, closed with Escape | Works; focus returns to the button |
| Find my size, the original journey | Still works |
| Page errors | None |

axe found one fault that was already on main: at phone width the picture gallery scrolls but could not be reached by keyboard (`scrollable-region-focusable`). It is now focusable and labelled.

## The tests fail when the page and server disagree

Each change was made on purpose, `app/tests/test_shop_page.py` was run, and the change was undone.

| Change | Result |
| --- | --- |
| Page also sends `height_cm` | 1 test fails |
| Page offers a fit value the server refuses | 1 test fails |
| A number box is added to the form | 1 test fails |
| Server renames its "none of these sizes" option | 1 test fails |
| `/api/brands` removed from the list of known routes | 1 test fails |

## Limits

There is still no ground truth for cross brand answers: the page shows what the charts support, not what shoppers reported. No screen reader has been used yet.
