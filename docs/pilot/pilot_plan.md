# Pilot plan and cost estimate

Report appendix A9. Issue #38.

The prototype shows the method works on public data. It cannot show that shoppers buy one size instead of two, or that fewer jeans come back. Only a pilot with a real retailer can. This plan says what that pilot tests, how, what it measures, when it would be stopped, what it costs and when it pays back.

Every number in section 8 is worked out by `tools/pilot_estimate.py` from two files, `assumptions.csv` and `costs.csv` in this folder. Each assumption is marked as taken from a source, a statistical convention, or an assumption with its reason. To change a number, edit the CSV and run `python tools/pilot_estimate.py`; a test fails if this document and the files disagree.

## 1. Question

Does offering The Fitting Room next to the size picker reduce size related returns and bracketing for one brand's women's jeans, without lowering sales, while its stated confidence stays honest on real fit reports?

## 2. Hypotheses

| # | Hypothesis | Why it matters |
| --- | --- | --- |
| H1 | Units bought after using the tool are returned for size or fit less often than units bought after using the size chart | The business case (001) |
| H2 | Orders placed after using the tool hold two or more sizes of one style less often | 001 feedback: the value depends on bracketing shoppers changing behaviour. This is the assumption the pilot tests directly |
| H3 | On fit reports from pilot orders, the recommended size fits as often as its stated confidence says (calibration error under 5%) | Criterion C2, tested on the partner's own garments rather than ModCloth |
| H4 | Fit reports on the same brand's garments are stronger evidence than the cross brand reports in ModCloth | ADR 0001: the learned sensor was weak, probably because ModCloth mixes brands |

## 3. Design

**Partner and scope.** One UK retailer, one brand's women's jeans, sold online. One brand, because ADR 0001 found cross brand fit reports to be weak evidence; the shopper names a pair of that brand they own. Cross brand translation (ADR 0006) stays available but is not what the pilot measures.

**Two arms, assigned by shopper.** Each shopper is put at random into the control arm or the tool arm the first time they reach a jeans product page, and stays there. Assigning by shopper rather than by visit stops one person seeing both and mixing the effects.

**The same entry point in both arms.** Both arms see the same "Find my size" link next to the size picker. In the control arm it opens the brand's size chart; in the tool arm it opens The Fitting Room. Only shoppers who click it are compared. Because the link looks the same in both arms, the shoppers who click are alike in both, and the comparison is still random.

Rejected alternatives:
* **Compare every shopper in each arm.** Only about a quarter of shoppers use a size tool (Leong et al., 2023), so the effect is diluted fourfold and the pilot needs about sixteen times as many units (section 8). Kept as a secondary analysis.
* **Compare tool users with non users.** Shoppers who choose a size tool differ from those who do not, so any difference could be the shoppers rather than the tool.
* **Compare before and after launch.** Jeans sales and returns change with the season and with promotions, which would hide a single digit effect.

## 4. Measures

The two primary measures are defined in code in `tools/pilot_metrics.py`, with tests, so the pilot computes exactly what this plan and the report say.

| Measure | Definition | Source | Role |
| --- | --- | --- | --- |
| Size related return rate | Units returned with a size or fit reason, divided by units sold | Partner's order lines and return reasons | Primary (H1) |
| Bracketing rate | Orders holding two or more sizes of one style, divided by orders holding that style | Partner's order lines | Primary (H2) |
| Calibration error | Gap between stated confidence and how often the size fitted, on fit reports | Fit reports linked to orders | Secondary (H3) |
| Sensor strength | How far one fit report moves the belief, relearned on pilot reports | `research/backtest`, rerun on pilot data | Secondary (H4) |
| Abstention rate | Share of recommendations where the tool says it is not sure | `GET /api/metrics` | Secondary; too high means too little help |
| Conversion | Product page visits that end in a jeans order | Partner analytics | Guardrail: must not fall |
| All returns | Units returned for any reason | Partner's order lines | Guardrail |
| Delete my data requests and complaints | Count | `GET /api/metrics`, customer service | Guardrail |

## 5. Decision at the end

* **Continue and widen** if the size related return rate is lower in the tool arm, with a 95% confidence interval that excludes no change, and conversion has not fallen by more than one percentage point.
* **Change and rerun** if bracketing falls but returns do not, or the abstention rate is above 40%: the tool earns trust but answers too rarely, so the sensor is relearned on pilot reports (H4) and the pilot repeated.
* **Stop** if returns or bracketing are no better, or conversion falls by more than one percentage point.

## 6. Stop rules while it runs

The pilot is paused if any of these happens: a personal data breach; the server error rate above 1% for a day; the abstention rate above 60% for a week (the model is not working on this brand); conversion in the tool arm more than three percentage points below control for two weeks running.

## 7. Before launch: data protection and security

The threat model (`docs/security/threat_model.md`, section 5) concludes that a pilot needs a DPIA, owned by the retailer as controller, because the tool is innovative technology that infers something about a person's body. The pilot also joins fit reports to order lines, which is data matching. Before launch:

* The DPIA is completed with the partner's data protection officer, using the threat model as the draft, and a lawful basis is recorded.
* The residual risks in section 6 of the threat model are closed: HTTPS and connection limits, the shopper ID linked to the retailer's login, proof of purchase and rate limits before fit reports are learned from, a strict Content Security Policy, retention for inactive shoppers, backups and logs.
* An external penetration test covers the hosting, which the threat model leaves out of scope.
* Shoppers in both arms are told in the privacy notice that a size tool trial is running.

Each of these is costed in section 8.

## 8. Numbers

<!-- BEGIN generated by tools/pilot_estimate.py; edit the CSV files, not this block -->

### Assumptions

| Name | Value | Unit | Kind | Basis |
| --- | --- | --- | --- | --- |
| `online_return_rate` | 0.30 | share of units | source | Leong et al. (2023) Solving fashion's product returns, p. 18: about 30% of UK online purchases returned against about 10% in store (2020) |
| `size_share_of_returns` | 0.76 | share of returns | source | EY (2016) Digital future or fairytale? Zero clothing returns: 76% of returns sent back for fit or size. Older than the other sources; replace with the partner's own reason codes |
| `reduction_low` | 0.04 | relative fall in size related returns | source | Nestler et al. (2021) SizeFlags, KDD: about 4% to 8% fewer size related returns in continuous evaluation |
| `reduction_mid` | 0.06 | relative fall in size related returns | assumption | Midpoint of the Nestler et al. (2021) range; used for the costed scenario |
| `reduction_high` | 0.08 | relative fall in size related returns | source | Nestler et al. (2021) SizeFlags, KDD: upper end of the same range |
| `tool_uptake` | 0.25 | share of jeans units | source | Leong et al. (2023), p. 58: only 20 to 25% of customers use size calculators; the upper end is taken because the entry sits next to the size picker |
| `baseline_bracketing_rate` | 0.15 | share of orders | assumption | EY (2016): 15% of women ordered more than one of an item to try sizes. That is a share of shoppers, used here as the share of orders until the partner's data replaces it |
| `bracketing_reduction_small` | 0.10 | relative fall in bracketing | assumption | No published figure; the pilot exists to measure it. Three sizes of effect show what the pilot can detect |
| `bracketing_reduction_medium` | 0.20 | relative fall in bracketing | assumption | As above |
| `bracketing_reduction_large` | 0.30 | relative fall in bracketing | assumption | As above |
| `alpha` | 0.05 | two sided | convention | Usual significance level |
| `power` | 0.80 | probability | convention | Usual power: an effect of the stated size is found four times in five |
| `weekly_units` | 10000 | women's jeans units sold online a week | assumption | Costed scenario for a mid sized UK retailer; the duration table shows other volumes. Replace with the partner's figure |
| `returns_window_weeks` | 4 | weeks | assumption | A 28 day returns window, so the last orders can still come back before analysis |
| `jeans_price` | 40 | GBP | assumption | Typical high street women's jeans price; replace with the partner's average selling price |
| `return_cost_share` | 0.65 | share of retail price | source | Leong et al. (2023), p. 18: processing an online return costs about 55 to 75% of the retail price; midpoint taken |
| `day_rate` | 500 | GBP a day | assumption | Contract developer day rate; check against a current UK rate survey before citing |

### Units needed to detect a fall in size related returns

Baseline size related return rate: 30.0% of units returned times 76.0% of returns for size or fit = **22.8% of units**.

| Effect (relative fall) | Control rate | Treatment rate | Units per arm | Units in total |
| --- | --- | --- | --- | --- |
| 4.0% | 22.8% | 21.9% | 32,747 | 65,494 |
| 6.0% | 22.8% | 21.4% | 14,448 | 28,896 |
| 8.0% | 22.8% | 21.0% | 8,066 | 16,132 |

Comparing all shoppers instead, the midpoint effect shrinks to 1.5% because only 25.0% use the tool, and each arm would need **234,978 units**.

### Orders needed to detect a fall in bracketing

| Effect (relative fall) | Control rate | Treatment rate | Orders per arm | Orders in total |
| --- | --- | --- | --- | --- |
| 10.0% | 15.0% | 13.5% | 8,525 | 17,050 |
| 20.0% | 15.0% | 12.0% | 2,036 | 4,072 |
| 30.0% | 15.0% | 10.5% | 862 | 1,724 |

### How long the pilot runs

At the midpoint effect (6.0%), with 25.0% of units going through the entry point and a 4 week returns window:

| Women's jeans units a week | Through the entry point a week | Weeks in total |
| --- | --- | --- |
| 5,000 | 1,250 | 28 |
| 10,000 (costed) | 2,500 | 16 |
| 20,000 | 5,000 | 10 |
| 40,000 | 10,000 | 7 |

### Cost of the pilot

Costed scenario: 10,000 units a week, so 16 weeks, billed as 4 months. Day rate £500.

| Item | Kind | Days | Other costs | Cost | Why |
| --- | --- | --- | --- | --- | --- |
| HTTPS and a reverse proxy with connection limits | one off | 2 | £0 | £1,000 | Threat model T11 and transport security |
| Link the shopper ID to the retailer's login | one off | 5 | £0 | £2,500 | Threat model T6; ADR 0002 and 0003 name the bearer ID as a pilot blocker |
| Join recommendations and fit reports to order lines with proof of purchase | one off | 5 | £0 | £2,500 | Threat model T12; requirement FR12; needed to measure both primary measures |
| Rate limits on fit reports | one off | 1 | £0 | £500 | Threat model T12 (model poisoning) |
| Move script and styles into files and add a strict Content Security Policy | one off | 1 | £0 | £500 | Threat model T9 |
| Move from SQLite to a managed database with backups | one off | 3 | £0 | £1,500 | ADR 0002 (one writer at a time) |
| Expire inactive shoppers and set backup and log retention | one off | 1 | £0 | £500 | Threat model T4; ADR 0004 and 0005 |
| Random assignment and the same entry point in both arms | one off | 3 | £0 | £1,500 | Pilot design: triggered comparison |
| Enter and check the partner's own size charts | one off | 2 | £0 | £1,000 | ADR 0006: only charts read from the brand's own pages |
| Export metrics to the partner's monitoring | one off | 2 | £0 | £1,000 | ADR 0005: counters reset on restart and are not shared |
| DPIA with the partner's data protection officer | one off | 3 | £0 | £1,500 | Threat model section 5: a pilot needs a DPIA |
| Usability and accessibility test with five shoppers | one off | 3 | £200 | £1,700 | Five participants at 40 GBP each (assumption) |
| External penetration test before launch | one off | 0 | £4,000 | £4,000 | Assumption; get a quote. Threat model scope excludes hosting |
| Monitoring and support while the pilot runs | monthly | 4 a month | £0 | £8,000 | One day a week |
| Hosting for the app and database | monthly | 0 a month | £100 a month | £400 | Assumption; check the chosen provider's price page |
| Analysis and relearning the sensor on pilot fit reports | one off | 5 | £0 | £2,500 | ADR 0001: relearn on same brand garment linked reports |
| **Total** | | | | **£30,600** | |

### Payback

* Cost of one size return: £40 times 65.0% = £26.
* If the tool is kept after the pilot, at 10,000 units a week and the midpoint effect it avoids about 1,778 size returns a year, worth about **£46,238 a year** in handling alone (not counting resale value or carbon).
* The pilot costs **£30,600**, so the saving pays it back in about **35 weeks** of use after the pilot, if the midpoint effect holds.
* At the low effect (4.0%) the saving is £30,826 a year; at the high effect (8.0%) it is £61,651.

<!-- END generated -->

## 9. What the numbers show

* A realistic effect is small. Published probabilistic size tools cut size related returns by about 4% to 8% (Nestler et al., 2021), so a pilot needs tens of thousands of units through the entry point. A small trial of a few hundred shoppers could not tell success from chance, and its result should not be reported as one.
* The triggered design is what makes the pilot affordable: comparing every shopper would need about sixteen times as many units.
* Bracketing is easier to detect than returns if its fall is 20% or more, because that is a larger change in absolute terms than a 6% fall in returns from a similar base. If H2 holds, it should show first.
* The retailer's volume decides the length. At the costed volume the pilot runs for about four months; a retailer selling half as many jeans online would need over half a year.
* Most of the cost is making the prototype safe to run on real shoppers (section 7), not the AI. The model itself is already built.

## 10. Limits of this estimate

* The baseline rates combine a 2023 UK survey with an older EY figure; the partner's own return reasons replace both before the pilot is sized.
* Units in one order are not independent: a bracketed order usually returns a unit. The unit level test above therefore understates the units needed. The analysis should compare orders or adjust for clustering, and the pilot should be sized again once the partner's data shows how strong this is.
* No published figure exists for how much a size tool reduces bracketing, so the bracketing table shows three sizes of effect rather than one estimate.
* The day rate, hosting, penetration test and jeans price are assumptions to be replaced with quotes and the partner's figures.
* The saving counts return handling only. It leaves out resale value lost on returned stock, the carbon of reverse logistics (about 750,000 tonnes of CO2 from UK returns in 2022, Leong et al., 2023) and any change in sales.

## Sources

* EY (2016) *Digital future or fairytale? Zero clothing returns*, survey of 1,000 UK shoppers, reported by Cambridge Network, 27 September 2016: https://www.cambridgenetwork.co.uk/node/510112
* Leong, C., Wu, E., Federowski, R., Gehin, S., Dubé, S. and Bartlett, S. (2023) *Solving fashion's product returns*. London: British Fashion Council Institute of Positive Fashion: https://inmotion.dhl/uploads/content/2023/05_Fashion/01_IPF-Report/Report.pdf
* Nestler, A., Karessli, N., Hajjar, K., Weffer, R. and Shirvany, R. (2021) 'SizeFlags: reducing size and fit related returns in fashion e-commerce', *KDD '21*. ACM. doi:10.1145/3447548.3467160
* Sample size formula for comparing two proportions: Fleiss, J.L., Levin, B. and Paik, M.C. (2003) *Statistical methods for rates and proportions*. 3rd edn. Wiley, chapter 4 (without continuity correction).
