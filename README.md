# The Fitting Room

An AI size recommender for jeans that uses a pair you already own as the size guide, instead of body measurements.

Built as the proof of concept for QMUL IOT6000U Digital Innovation and Product Development.

## How it works

The recommender has three layers, kept separate on purpose:

1. **Product matching.** TF IDF retrieval matches the shopper's description to a catalogue product.
2. **Starting size.** A transparent chart rule turns the owned size and how it fits into a starting size.
3. **Confidence.** A Bayesian belief over sizes gives a confidence level. The app abstains when the top size holds less than 50% of the belief, and updates the belief from fit reports after delivery.

No height, weight or body measurements are collected.

## What is stored

Saved pairs and fit reports are kept in a local SQLite file, `app/data/fitting_room.db`, which is never committed. Each shopper is a random ID kept in their browser; there are no names, emails or body data. Every query is parameterised. See [ADR 0002](docs/adr/0002-store-data-in-sqlite.md).

The belief behind each recommendation stays on the server. The browser gets a random recommendation ID and sends back only that ID, the size worn and how it fitted, so it cannot choose the probabilities the update starts from, and each recommendation counts as one fit report at most. See [ADR 0003](docs/adr/0003-keep-the-belief-on-the-server.md).

## Results

Backtested on 2,213 ModCloth shoppers the model never saw (five fold cross validation by shopper):

* Stated confidence is on average within 3 points of the real hit rate, down from 13 points with the 001 hand set model.
* Abstaining below 50% confidence still serves 78% of shoppers and lifts exact size accuracy from 51% to 54%.
* Learning showed that a fit report on another brand's garment is weak evidence, which shapes what the pilot must collect.

Full analysis: [research/backtest/backtest.ipynb](research/backtest/backtest.ipynb) [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/joellesteiner/the-fitting-room/blob/main/research/backtest/backtest.ipynb)

## Sizes across brands

On the shop page, choose **My size in another brand**. Tell the app a size you own in one brand and how it fits, and it suggests a size in another brand. The same thing through the API: `POST /api/translate` with `from_brand`, `from_size`, `feel` and `to_brand`; `GET /api/brands` lists what is available. It uses each brand's published waist and hip per size, so nobody is asked for measurements, and it says "not sure" when a size falls between two of the other brand's sizes or outside its range.

Charts are stored in `app/model/brand_size_charts.csv` with the source page and date for every row: Levi's, ASOS Design (Petite, Tall, Curve), Next and Mango. Zara, H&M and Primark are not included yet because their charts could not be read from their own websites. Examples: [evidence/poc/20261130_cross_brand_examples.md](evidence/poc/20261130_cross_brand_examples.md). Decision: [ADR 0006](docs/adr/0006-translate-sizes-across-brands-with-size-charts.md).

## Logs and metrics

The server writes one JSON line per request to standard output, for example:

```
{"time": "2026-11-30T21:05:35Z", "method": "POST", "route": "/api/recommend", "status": 200, "duration_ms": 3.3, "outcome": "abstain"}
```

Those six fields are the only ones written. There is no IP address, shopper or recommendation ID, query string, search text, request body or browser name, front end files such as fonts and images are logged as `static`, and any path the app does not serve is logged as `other`. To keep the logs, redirect them: `python server.py > requests.log`.

`GET /api/metrics` returns counts since the server started: requests per route, responses by status class, recommendations, abstentions, fit reports by kind, the abstention rate and the slowest response per route. See [ADR 0005](docs/adr/0005-logs-and-metrics-without-personal-data.md).

## Security checks

Every push and pull request, and every Monday, the `security` workflow runs:

* **bandit** over the app, research and tools code. Any finding fails the build.
* **pip-audit** on every requirements file, at the newest versions pip would install and at the oldest versions the ranges allow.
* Tests that fail if a requirements file is added without being scanned.

Dependabot proposes monthly upgrades for the Python packages and the GitHub Actions. To run the same scans locally from the repository root:

```
pip install -r requirements-security.txt
bandit -r app research tools -x app/tests,research/backtest/tests,tools/tests
pip-audit -r app/requirements.txt
python -m unittest discover -s tools/tests
```

See [ADR 0007](docs/adr/0007-security-scanning-in-ci.md).

When an advisory has no fixed release and cannot be reached from our code, it can be accepted for one requirements file in `.github/audit_exceptions.csv`, with a reason and a review date after which the build fails again. See [ADR 0008](docs/adr/0008-accept-a-known-vulnerability-only-with-a-reason-and-a-review-date.md).

## Threat model

[docs/security/threat_model.md](docs/security/threat_model.md) lists sixteen threats found with STRIDE, names each in OWASP Top 10 (2021) or UK GDPR terms, scores it for likelihood and impact before and after its mitigation, and screens the pilot against the ICO's DPIA criteria. Each threat points to the test or recorded request that shows its mitigation working; `app/tests/test_threats.py` holds the attacks added for it. The register is `docs/security/risk_register.csv`; after editing it, run `python tools/make_risk_matrix.py` to rebuild the tables and the risk matrix picture.

## Pilot plan

[docs/pilot/pilot_plan.md](docs/pilot/pilot_plan.md) sets out how a retailer pilot would test whether the tool cuts size related returns and bracketing (orders with two or more sizes of one style): a randomised comparison of shoppers who open the same size link, the measures, the decision and stop rules, what must be fixed before real shoppers use it, and its cost and payback. Its numbers come from `docs/pilot/assumptions.csv` and `docs/pilot/costs.csv`, each assumption with its source or reason; after editing them, run `python tools/pilot_estimate.py`. The two primary measures are defined in `tools/pilot_metrics.py`.

## Repository layout

| Path | Contents |
| --- | --- |
| `app/` | Web prototype: Python server, recommendation engine, SQLite storage, learned model file and tests |
| `app/static/` | Front end: the Indigo Yard demo shop page, its fonts and images. This is the only folder the server lets a browser fetch from |
| `tools/` | `make_denim_images.js`, which draws the shop's denim illustrations |
| `research/backtest/` | Learned model and backtest: code, tests, notebook, results and charts |
| `research/modcloth/` | 001 fit classifier experiment on the ModCloth dataset |
| `docs/adr/` | Architecture decision records |
| `docs/design/` | Requirements, user stories, architecture and data flow diagrams for version 1 (001) and version 2, and the design change log |
| `docs/security/` | Threat model, risk register and DPIA screening |
| `docs/pilot/` | Pilot plan and cost estimate, with the assumptions and costs they are built from |
| `tools/` | Helper for the dependency audit, the risk matrix builder, the pilot estimate and the pilot measures, with tests for the security scanning setup, the design documents, the threat register and the pilot plan |
| `evidence/` | Screenshots and records supporting the report |

## Running the prototype

Requires Python 3.10 or later.

```
cd app
pip install -r requirements.txt
python -m unittest discover -s tests
python server.py
```

Then open http://127.0.0.1:8799. On Windows you can double click `app/START_WINDOWS.bat` instead.

To use a different database file, set `FITTING_ROOM_DB` before starting the server. To start afresh, delete `app/data/fitting_room.db`.

## Your data

The prototype never asks for a name, email, height, weight or any other body measurement, and the server refuses any request that tries to send one (400, `Unexpected field`). What it does keep is listed at the top of `app/storage.py`.

* **Delete my data:** the button on the first step, or `DELETE /api/shopper` with the `X-Shopper-Id` header, removes the shopper and every saved pair, fit report and recommendation linked to them. SQLite `secure_delete` overwrites the deleted rows in the file.
* **Retention:** recommendations are deleted after 30 days. A fit report outlives its recommendation and keeps only product, size worn and fit.

See [ADR 0004](docs/adr/0004-delete-my-data-and-retention.md).

## Research data

The ModCloth dataset (Misra, Wan and McAuley, 2018) is not stored in this repository. Download `modcloth_final_data.json` from the authors' release and pass its path to the script:

```
python research/modcloth/experiment.py path/to/modcloth_final_data.json
python research/backtest/backtest.py path/to/modcloth_final_data.json --write-app-model
python research/backtest/charts.py
```

The notebook downloads the data itself.

## Status

Proof of concept. The sensor model is learned from ModCloth; the belief width and the 50% abstain bar are design choices that a pilot will tune.
