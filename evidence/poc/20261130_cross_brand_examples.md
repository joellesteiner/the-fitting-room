# Cross brand size translations from published charts

**Date:** 30 November 2026
**Issue:** #22
**Made with:** `cd app; python -c "import brand_sizing; print(brand_sizing.example_table(feel=0))"` (feel -2 and 2 for the other tables)

Every Levi's waist size translated into each other brand range, using the charts in `app/model/brand_size_charts.csv`. A cell gives the recommended size and how much of the belief it holds. "not sure" means the closest size holds under 50%; the size after it is the closest one. "outside chart" means the Levi's size is beyond that brand's range.

## Worked example: Levi's W28 that fits just right, to Mango

* The Levi's chart gives W28 as waist 74 cm, hip 96.5 cm.
* Mango UK 10 (M) is waist 72, hip 100: 4.0 cm away. Mango UK 8 (S) is 66 and 94: 8.4 cm away. UK 12 (L) is 78 and 106: 10.3 cm away.
* Belief: UK 10 68%, UK 8 13%, UK 12 4%, none of these sizes 15%. UK 10 is over 50%, so it is recommended.
* The same pair lands on Next UK 12 and ASOS Tall UK 12, so the UK number on the label is not a reliable guide between brands.

## Levi's pair fits just right

| Levi's | ASOS Design Petite | ASOS Design Tall | ASOS Design Curve | Next | Mango |
| --- | --- | --- | --- | --- | --- |
| W24 | not sure (UK 8?, 43%) | not sure (UK 6?, 39%) | outside chart | not sure (UK 6?, 43%) | not sure (UK 6 (XS)?, 43%) |
| W25 | not sure (UK 8?, 41%) | not sure (UK 8?, 47%) | outside chart | not sure (UK 6?, 41%) | not sure (UK 6 (XS)?, 43%) |
| W26 | UK 10 (63%) | UK 10 (52%) | outside chart | not sure (UK 8?, 43%) | UK 8 (S) (59%) |
| W27 | not sure (UK 12?, 47%) | UK 10 (58%) | outside chart | not sure (UK 10?, 47%) | not sure (UK 8 (S)?, 40%) |
| W28 | UK 12 (64%) | UK 12 (56%) | outside chart | not sure (UK 12?, 45%) | UK 10 (M) (68%) |
| W29 | not sure (UK 14?, 47%) | UK 12 (58%) | outside chart | UK 12 (56%) | UK 10 (M) (55%) |
| W30 | UK 14 (63%) | UK 14 (53%) | outside chart | not sure (UK 14?, 46%) | UK 12 (L) (56%) |
| W31 | UK 16 (61%) | not sure (UK 14?, 48%) | outside chart | UK 14 (53%) | UK 12 (L) (57%) |
| W32 | UK 16 (78%) | UK 16 (74%) | outside chart | UK 16 (70%) | UK 14 (XL) (74%) |
| W33 | outside chart | UK 18 (62%) | UK 18 (83%) | UK 18 (58%) | not sure (UK 14 (XL)?, 45%) |
| W34 | outside chart | UK 18 (81%) | not sure (UK 18?, 47%) | UK 18 (51%) | UK 16 (XXL) (61%) |

Of 55 cells, 18 are "not sure" and 11 are "outside chart".

## Levi's pair feels a little tight

| Levi's | ASOS Design Petite | ASOS Design Tall | ASOS Design Curve | Next | Mango |
| --- | --- | --- | --- | --- | --- |
| W24 | not sure (UK 8?, 44%) | not sure (UK 8?, 46%) | outside chart | not sure (UK 6?, 44%) | not sure (UK 6 (XS)?, 45%) |
| W25 | UK 10 (60%) | not sure (UK 10?, 42%) | outside chart | not sure (UK 8?, 45%) | UK 8 (S) (55%) |
| W26 | not sure (UK 10?, 50%) | UK 10 (62%) | outside chart | not sure (UK 10?, 45%) | UK 8 (S) (50%) |
| W27 | UK 12 (63%) | UK 12 (53%) | outside chart | not sure (UK 12?, 42%) | UK 10 (M) (65%) |
| W28 | not sure (UK 12?, 50%) | UK 12 (63%) | outside chart | UK 12 (58%) | UK 10 (M) (64%) |
| W29 | UK 14 (63%) | UK 14 (53%) | outside chart | not sure (UK 14?, 46%) | UK 12 (L) (56%) |
| W30 | UK 14 (53%) | UK 14 (64%) | outside chart | UK 14 (64%) | UK 12 (L) (70%) |
| W31 | UK 16 (78%) | UK 16 (67%) | outside chart | UK 16 (59%) | UK 14 (XL) (57%) |
| W32 | UK 16 (62%) | UK 16 (52%) | UK 18 (72%) | UK 16 (52%) | UK 14 (XL) (66%) |
| W33 | outside chart | UK 18 (83%) | UK 18 (84%) | UK 18 (79%) | UK 16 (XXL) (70%) |
| W34 | outside chart | UK 18 (64%) | UK 20 (70%) | UK 20 (63%) | UK 20 (1XL) (58%) |

## Levi's pair feels a little loose

| Levi's | ASOS Design Petite | ASOS Design Tall | ASOS Design Curve | Next | Mango |
| --- | --- | --- | --- | --- | --- |
| W24 | not sure (UK 6?, 39%) | not sure (UK 4?, 38%) | outside chart | UK 4 (58%) | UK 4 (XXS) (58%) |
| W25 | not sure (UK 8?, 46%) | not sure (UK 6?, 37%) | outside chart | not sure (UK 6?, 45%) | not sure (UK 6 (XS)?, 46%) |
| W26 | not sure (UK 10?, 46%) | not sure (UK 8?, 45%) | outside chart | not sure (UK 8?, 40%) | not sure (UK 8 (S)?, 42%) |
| W27 | UK 10 (61%) | UK 10 (60%) | outside chart | not sure (UK 8?, 39%) | UK 8 (S) (58%) |
| W28 | not sure (UK 12?, 50%) | UK 10 (56%) | outside chart | not sure (UK 10?, 48%) | not sure (UK 10 (M)?, 44%) |
| W29 | UK 12 (61%) | UK 12 (62%) | outside chart | UK 12 (52%) | UK 10 (M) (69%) |
| W30 | not sure (UK 14?, 47%) | UK 12 (58%) | outside chart | UK 12 (56%) | UK 10 (M) (55%) |
| W31 | UK 14 (53%) | UK 14 (64%) | outside chart | UK 14 (64%) | UK 12 (L) (70%) |
| W32 | UK 16 (78%) | UK 16 (67%) | outside chart | UK 16 (59%) | UK 14 (XL) (57%) |
| W33 | UK 16 (69%) | UK 16 (61%) | UK 18 (68%) | UK 16 (61%) | UK 14 (XL) (72%) |
| W34 | outside chart | UK 18 (86%) | UK 18 (76%) | UK 18 (76%) | UK 16 (XXL) (76%) |

## What this shows

* Charts alone often leave a shopper between two sizes. The fit of the pair they own settles many of these (Levi's W27 to Mango: not sure when just right, UK 10 when tight, UK 8 when loose).
* Mango has no UK 18, so a tight Levi's W34 jumps from UK 16 to UK 20 (1XL).
* ASOS Curve starts at UK 18, so most Levi's sizes are outside it, and the app says so rather than guessing.
* These are chart translations, not yet tested against real cross brand fit reports (see ADR 0006).
