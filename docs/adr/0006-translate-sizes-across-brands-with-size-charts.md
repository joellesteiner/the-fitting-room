# ADR 0006: Translate sizes across brands through published size charts

**Status:** Proposed, 30 November 2026

## Context

The product's promise is that a shopper who knows their size in one brand can find their size in another: "my Levi's W28 fit well, which Mango size should I buy?". Until now the app translated only between Levi's styles, using one Levi's chart. The 001 backtest (ADR 0001) also showed that a pair from another brand is weak evidence when sizes are treated as the same number across brands, because brands cut differently.

Brands do publish size charts that give, for each size, the waist and hip it is made for. These charts put every brand on the same scale, centimetres, without asking the shopper for any measurement.

## Decision

* Store the women's size charts of brands whose own website could be read: Levi's (jeans), ASOS Design Petite, Tall and Curve (jeans), Next (general chart) and Mango (general bottoms chart), in `app/model/brand_size_charts.csv`, with the source page and date on every row. 56 sizes in total.
* Leave out Zara, H&M, Primark and Marks & Spencer. Zara's figures were only on a third party site, H&M's only on a domain that could not be confirmed as H&M's, Primark publishes conversions without measurements, and the M&S page could not be read. A wrong chart would give a confident wrong answer, which is worse than no answer.
* Translate in three steps (`app/brand_sizing.py`):
  1. Read the waist and hip of the size the shopper owns from that brand's chart, and move both by 2 cm if the pair feels a little tight (more room needed) or loose (less), the same rule the Levi's engine uses.
  2. Measure the straight line distance in cm from that point to every size in the other brand's chart, waist and hip counted equally.
  3. Give each size a Gaussian weight with a spread of 4 cm, add a "none of these sizes" option weighted as a size 8 cm away, and normalise so the belief adds up to 1. Recommend the closest size only if it holds at least 50%; otherwise say "not sure" and why.
* `GET /api/brands` lists the brands, sizes and sources. `POST /api/translate` accepts exactly `from_brand`, `from_size`, `feel` and `to_brand` and refuses any other field, so a waist or hip in centimetres cannot be sent (as in ADR 0004).
* Nothing is stored. The measurements exist only while one answer is worked out.

## Consequences

* The app now answers the question it was designed for, across six brand ranges. Worked examples for every Levi's size are in `evidence/poc/20261130_cross_brand_examples.md`.
* Of 55 translations from Levi's sizes that fit just right, 18 come out "not sure" because the Levi's size sits between two sizes of the other brand, and 11 fall outside a range, almost all of them in ASOS Curve, which starts at UK 18. That is the honest result from charts alone, and it shows where the AI has to add something: how the owned pair fits often settles it (Levi's W27 to Mango is not sure when it fits just right, UK 10 when tight, UK 8 when loose).
* The 4 cm spread and the 8 cm "none of these sizes" weight are design choices, not learned. There is no cross brand ground truth in the ModCloth data (it has no brand names), so the translation is not yet backtested. A pilot must collect fit reports on the size bought in the second brand, which the app already stores.
* Charts describe bodies, not finished jeans, and Next and Mango publish general charts rather than jeans charts. The answer carries these warnings.
* The waist and hip implied by a size is a rough body measurement, worked out rather than asked for. It is not stored, logged or returned as the shopper's measurement; the response shows only the chart values for the two sizes.

## Alternatives considered

* **A fixed conversion table** (Levi's W28 = UK 10 everywhere). Rejected: the charts show the same Levi's W28 lands on Mango UK 10 but Next and ASOS UK 12, so a single table is wrong by design.
* **Ask the shopper for their waist and hip.** Rejected: the product promises no body data, many shoppers do not know their measurements, and a size they own already encodes them.
* **Learn every product's true size from fit reports** (Misra, Wan and McAuley, 2018). Kept as the next step rather than rejected: it needs fit reports across brands that this prototype does not yet have, and the charts give a sound starting point for a product with no reports.
* **Waist only.** Rejected: jeans fit at the hip as well, and the tests show waist only changes the answer in several cases (for example Levi's W28 to Mango).
* **Include Zara, H&M and Primark from third party pages.** Rejected for now (see Decision). They can be added once read from the brands' own pages.
