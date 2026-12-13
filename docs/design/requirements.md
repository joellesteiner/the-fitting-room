# Requirements

Version 2, 13 December 2026. Priorities use MoSCoW (Must, Should, Could, Won't this time). Status is checked against `main` on the same date. User stories that need each requirement are in [user_stories.md](user_stories.md).

## Functional requirements

| ID | Requirement | Priority | Status | Evidence |
| --- | --- | --- | --- | --- |
| FR1 | The shopper describes a pair they already own: style, waist size and how it fits (a little tight, just right, a little loose). No body measurements are asked for. | Must | Met | `RECOMMEND_FIELDS` in `app/server.py`; Find my size panel in `app/static/index.html` |
| FR2 | The shopper's own words for the next pair are matched to a catalogue product with TF IDF, and the app says when even the best match is too weak to trust. | Must | Met | `rank` and `RETRIEVAL_MIN` in `app/recommendation_engine.py` |
| FR3 | The app recommends a size with a stated confidence, taken from a belief over every size. | Must | Met | `recommend` in `app/recommendation_engine.py` |
| FR4 | The app says "not sure" instead of a size when the top size holds under 50% of the belief, and says why. | Must | Met | `ABSTAIN_BELOW`; [ADR 0001](../adr/0001-learn-the-sensor-model.md) |
| FR5 | The shopper can see how the answer was worked out: the rule size, the belief and the reasons. | Must | Met | "How we worked it out" section of the shop page |
| FR6 | After delivery the shopper reports the size worn and how it fitted, and the belief is updated by Bayes' rule using probabilities learned from real shoppers. | Should | Met | `POST /api/report`; [ADR 0003](../adr/0003-keep-the-belief-on-the-server.md) |
| FR7 | The shopper can choose to have the shop remember the pair they own. Remembering is off until they tick it. | Should | Met | `POST /api/wardrobe`; Remember box unticked by default (PR #31) |
| FR8 | The shopper can delete everything held about them in one step. | Must | Met | `DELETE /api/shopper`; [ADR 0004](../adr/0004-delete-my-data-and-retention.md) |
| FR9 | The shopper can turn a size they know in one brand into a size in another brand, using each brand's published size chart. | Should | Partly met: the server does it; the shop page does not offer it yet | `POST /api/translate`, `GET /api/brands`; [ADR 0006](../adr/0006-translate-sizes-across-brands-with-size-charts.md) |
| FR10 | The shopper can search the shop in their own words. | Could | Met | `POST /api/search` (PR #31) |
| FR11 | The operator can see how often the app recommends, abstains and receives each kind of fit report, without any personal data. | Could | Met | `GET /api/metrics`; [ADR 0005](../adr/0005-logs-and-metrics-without-personal-data.md) |
| FR12 | Accounts and login, proof of purchase before a fit report, and learning a true size per product from fit reports. | Won't this time | Not started; planned for a pilot | Next steps in the report, section 8.3 |

## Non functional requirements

| ID | Requirement | Priority | Target | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Data minimisation | Must | No height, weight or body measurement can reach the server: any field outside an endpoint's allowed list is refused with 400 | Met | Tests in `app/tests`; `evidence/security/20261126_delete_my_data.md` |
| NFR2 | Honest confidence | Must | Expected calibration error under 5% on shoppers the model never saw | Met: 3.1% (001 assumed model: 13.0%) | `research/backtest/results/metrics.json`; Colab notebook |
| NFR3 | Useful abstention | Must | Accuracy rises when the app abstains, while most shoppers still get an answer | Met: 51% to 54% exact accuracy, 78% of shoppers still served | `research/backtest/results/coverage_vs_accuracy.png` |
| NFR4 | Integrity of stored data and belief | Must | Every query parameterised; the server keeps its own belief and refuses any field it did not ask for | Met | [ADR 0002](../adr/0002-store-data-in-sqlite.md), [ADR 0003](../adr/0003-keep-the-belief-on-the-server.md); `evidence/security` |
| NFR5 | Exposure | Must | Only files in `app/static` can be downloaded; the database and source code cannot | Met | PR #18; `evidence/security/20261124_database_download_blocked.md` |
| NFR6 | Retention and erasure | Must | Recommendations kept at most 30 days; deleted rows overwritten in the database file | Met | `purge_old_recommendations` and `secure_delete` in `app/storage.py` |
| NFR7 | Privacy safe operations | Should | Each request logs exactly six fields; no IP address, ID, query string or request body | Met | [ADR 0005](../adr/0005-logs-and-metrics-without-personal-data.md) |
| NFR8 | Simple to run and explain | Must | Starts with `python server.py`; Python standard library plus scikit-learn; no external services; fonts and images bundled, so the page works offline | Met | `app/requirements.txt`; `app/README_START_HERE.md` |
| NFR9 | Accessibility | Should | No automated WCAG 2 A or AA failures (axe); every control usable by keyboard; no sideways scrolling from 320 to 1440 pixels wide | Partly met: automated, keyboard and width checks pass; no screen reader test yet | PR #31; `evidence/design` |
| NFR10 | Software supply chain | Should | Every push scanned by bandit and pip-audit; dependency updates proposed by Dependabot | Met | [ADR 0007](../adr/0007-security-scanning-in-ci.md); `.github/workflows/security.yml` |
| NFR11 | Change control | Must | Every change reaches `main` through a reviewed pull request with passing tests | Met | Pull requests #11 onwards; `.github/workflows/tests.yml` |

## What is deliberately not a requirement

* **Speed.** No response time target was set, because the prototype runs on one machine for one person. A pilot would need one.
* **Scale.** SQLite suits one server ([ADR 0002](../adr/0002-store-data-in-sqlite.md)); a pilot with many users would revisit this.
