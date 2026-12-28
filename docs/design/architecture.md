# Architecture and data flow

Version 1 is the 001 prototype as imported into this repository on 18 November 2026 (commit `88331c2`). Version 2 is `main` on 13 December 2026. Diagram sources are in [diagrams](diagrams); GitHub draws the Mermaid blocks below, and `evidence/design` holds the same diagrams as images for the report. What changed between the versions, and why, is in [change_log.md](change_log.md).

## The three AI layers

Both versions answer in three steps, and only the third is probabilistic.

1. **Retrieval.** TF IDF turns the shopper's description of the next pair into a catalogue product and a match score. Below a minimum score the product match is not trusted.
2. **Chart rule.** The brand's own size chart turns the size owned, and how it fits, into a starting size. This step is transparent and easy to check by hand.
3. **Belief.** A probability for every size, centred on the starting size, widened when the new style differs from the pair owned. The app recommends the top size only if it holds at least 50%; otherwise it abstains. A fit report after delivery updates the belief by Bayes' rule: multiply by the likelihood of that report for each size, then normalise.

The change that matters most between versions is where step 3's likelihoods come from: assumed in v1, learned from 8,774 repeat purchases by 2,213 ModCloth shoppers in v2 ([ADR 0001](../adr/0001-learn-the-sensor-model.md)).

## Version 1: the 001 prototype

```mermaid
%% Architecture v1: the 001 prototype as imported on 18 Nov 2026 (commit 88331c2)
flowchart LR
  subgraph Browser["Browser: four step form (app/index.html)"]
    UI["Steps 1 to 4: wardrobe, next pair, your size, after delivery"]
    HELD["Belief held in the page"]
  end
  subgraph Server["server.py: Python standard library HTTP server"]
    FILES["File handler serves the whole app folder"]
    API["/api/recommend and /api/report"]
  end
  subgraph AI["recommendation_engine.py"]
    TFIDF["TF IDF retrieval: words to a Levi's product"]
    CHART["Levi's chart rule: owned size to a starting size"]
    BAYES["Bayesian belief with an assumed sensor"]
  end
  LOG[("Default access log: IP address and full path")]

  UI -- "owned size, feel, intent, words" --> API
  API --> TFIDF --> CHART --> BAYES
  BAYES -- "belief and size" --> HELD
  HELD -- "belief as sent by the browser, worn size, fit" --> API
  FILES -. "any file, including source code" .-> UI
  API -.-> LOG
```

Weak points visible in this design, each fixed in v2:

* The belief made a round trip through the browser, and `/api/report` trusted whatever belief came back.
* The file handler served the whole `app` folder, so source code could be downloaded.
* The default access log recorded the client IP address and the full path, including any query string.
* Nothing was stored, so the app could not learn from fit reports, and there was no data to protect or delete.

```mermaid
%% Data flow v1: the 001 prototype
flowchart LR
  Shopper(["Shopper"])
  subgraph TB1["Browser"]
    Page["Four step form"]
  end
  subgraph TB2["Server"]
    P1["1 Recommend size"]
    P2["2 Update belief from fit report"]
  end
  D1[("Terminal access log: IP address, full path")]

  Shopper -- "pair owned, fit, style words" --> Page
  Page -- "owned size, feel, intent, query" --> P1
  P1 -- "belief and size" --> Page
  Page -- "belief, which the browser can change; worn size; fit" --> P2
  P2 -- "updated belief" --> Page
  P1 -.-> D1
  P2 -.-> D1
```

## Version 2: now

```mermaid
%% Architecture v2: main on 13 Dec 2026
flowchart LR
  subgraph Browser["Browser: Indigo Yard demo shop page (app/static)"]
    PAGE["Product page, size picker and Find my size panel"]
  end
  subgraph Server["server.py: Python standard library HTTP server"]
    STATIC["Serves app/static only"]
    VAL["Checks: allowed field lists, shopper ID format, request size"]
    ROUTES["/api routes"]
    OBS["observability.py: six field JSON log and metrics"]
  end
  subgraph AI["AI layers"]
    TFIDF["recommendation_engine.py: TF IDF retrieval"]
    CHART["Chart rule: owned size to a starting size"]
    BAYES["Bayesian belief with the learned sensor, abstains below 50%"]
    XB["brand_sizing.py: size in another brand from published charts"]
  end
  subgraph Stored["Stored on the server"]
    DB[("SQLite: shoppers, owned_pairs, recommendations, fit_reports")]
    SENSOR[("model/sensor_learned.json")]
    CHARTS[("model/brand_size_charts.csv")]
  end
  subgraph Offline["Offline research: research/backtest"]
    MOD[("ModCloth data, never committed")]
    LEARN["Learn the sensor and backtest by shopper, five folds"]
  end

  PAGE -- "JSON over HTTP, shopper ID in the X-Shopper-Id header" --> VAL --> ROUTES
  STATIC --> PAGE
  ROUTES --> TFIDF --> CHART --> BAYES
  ROUTES --> XB
  BAYES --> SENSOR
  XB --> CHARTS
  ROUTES -- "parameterised queries" --> DB
  ROUTES --> OBS
  MOD --> LEARN --> SENSOR
```

### Routes

| Route | Method | Purpose | Allowed fields |
| --- | --- | --- | --- |
| `/api/health` | GET | Liveness check | none |
| `/api/catalogue` | GET | Products and a link to the Levi's size chart | none |
| `/api/brands` | GET | Brands and sizes with a published chart | none |
| `/api/wardrobe` | GET, POST | Read or save the pair owned (opt in) | `product_id`, `size`, `feel` |
| `/api/recommend` | POST | Size, confidence or abstain, and a recommendation ID | `owned_size`, `feel`, `intent`, `query` |
| `/api/report` | POST | Fit after delivery; Bayes update from the stored prior | `recommendation_id`, `worn`, `report` |
| `/api/translate` | POST | Size in another brand from published charts | `from_brand`, `from_size`, `feel`, `to_brand` |
| `/api/search` | POST | Rank the catalogue against the shopper's words | `query` |
| `/api/shopper` | DELETE | Delete my data | none |
| `/api/metrics` | GET | Counts and abstention rate, no personal data | none |

A saved shopper is identified by a random 128 bit ID sent in the `X-Shopper-Id` header, never in the address.

### Data flow with trust boundaries

```mermaid
%% Data flow v2: main on 13 Dec 2026, with trust boundaries
flowchart LR
  Shopper(["Shopper"])
  subgraph TB1["Trust boundary: the browser, untrusted"]
    Page["Shop page"]
  end
  subgraph TB2["Trust boundary: the server"]
    P1["1 Validate request: allowed fields, ID format, size limit"]
    P2["2 Recommend size"]
    P3["3 Update belief from fit report"]
    P4["4 Save pair, opt in"]
    P5["5 Delete my data"]
    P6["6 Log and count"]
  end
  subgraph Stores["Server storage"]
    D2[("D2 recommendations: product and belief, 30 days")]
    D3[("D3 fit_reports: one per recommendation")]
    D1[("D1 shoppers and owned_pairs")]
    D4[("D4 request log: six fields, no IDs, no IP address")]
  end

  Shopper -- "pair owned, fit, style words" --> Page
  Page -- "every request, shopper ID only if saved" --> P1
  P1 --> P2
  P1 --> P3
  P1 --> P4
  P1 --> P5
  P1 --> P6
  P2 -- "belief" --> D2
  D2 -- "stored prior" --> P3
  P3 -- "saved shoppers only" --> D3
  P4 --> D1
  P5 -- "cascade delete, bytes overwritten" --> D1
  P6 --> D4
  P2 -- "size or not sure, confidence, recommendation ID" --> Page
```

| Flow | From | To | Data | Crosses a trust boundary |
| --- | --- | --- | --- | --- |
| F1 | Shopper | Shop page | Pair owned, how it fits, style words | No |
| F2 | Shop page | 1 Validate | JSON request; shopper ID only if the pair was saved | Yes: browser to server |
| F3 | 2 Recommend | D2 recommendations | Product and belief, against a random recommendation ID | No |
| F4 | 2 Recommend | Shop page | Size or not sure, confidence, recommendation ID, a copy of the belief to draw | Yes: server to browser |
| F5 | D2 recommendations | 3 Update belief | The stored prior for that ID, only for its owner | No |
| F6 | 3 Update belief | D3 fit_reports | Worn size and fit, one per recommendation, saved shoppers only | No |
| F7 | 4 Save pair | D1 shoppers and owned_pairs | Product, size, fit | No |
| F8 | 5 Delete my data | D1, and by cascade D2 and D3 | Delete by shopper ID; deleted bytes overwritten | No |
| F9 | 6 Log and count | D4 request log | Time, method, route name, status, duration, outcome | No |

Every flow into the server passes process 1, which refuses unknown fields, malformed IDs and oversized bodies before anything else runs. This table is the starting point for the STRIDE threat model (issue #6).

### Recommend, then report

```mermaid
%% Sequence v2: recommend, then report fit after delivery
sequenceDiagram
  actor S as Shopper
  participant P as Shop page
  participant A as server.py
  participant E as recommendation_engine.py
  participant D as SQLite
  S->>P: Pair owned, how it fits, style wanted
  P->>A: POST /api/recommend
  A->>A: Refuse any field outside the allowed list
  A->>E: recommend(owned size, feel, intent, query)
  E->>E: TF IDF match, chart rule, prior belief
  E-->>A: Size, confidence, belief
  A->>D: Save belief against a new recommendation ID
  A-->>P: Size or not sure, confidence, recommendation ID
  Note over P: The belief shown is a copy, the server keeps its own
  S->>P: After delivery: worn size and fit
  P->>A: POST /api/report with recommendation ID, worn, report
  A->>D: Read the stored prior for that ID and owner
  A->>E: Bayes update with the learned sensor
  opt Shopper saved their pair
    A->>D: Upsert one fit report for that recommendation
  end
  A-->>P: Updated belief, posterior not saved over the prior
```

### Data model

```mermaid
%% Data model v2: the SQLite tables in app/storage.py
erDiagram
  shoppers ||--o{ owned_pairs : "saves, opt in"
  shoppers |o--o{ recommendations : "receives, or none if not saved"
  shoppers ||--o{ fit_reports : makes
  recommendations |o--o| fit_reports : "reported on once"
  shoppers {
    TEXT id PK "random 128 bit ID"
    TEXT created_on "date only"
  }
  owned_pairs {
    INTEGER id PK
    TEXT shopper_id FK
    TEXT product_id
    INTEGER size "24 to 34"
    INTEGER feel "minus 2, 0 or 2"
    TEXT created_on
  }
  recommendations {
    TEXT id PK "random 128 bit ID"
    TEXT shopper_id FK "nullable"
    TEXT product_id
    TEXT belief "JSON probabilities"
    TEXT created_on "purged after 30 days"
  }
  fit_reports {
    INTEGER id PK
    TEXT shopper_id FK
    TEXT product_id
    INTEGER worn_size "24 to 34"
    TEXT report "tight, right or loose"
    TEXT created_on
    TEXT recommendation_id FK "unique, set null on purge"
  }
```

Dates are stored without times. Recommendations older than 30 days are purged whenever a new one is made; a fit report keeps its row when its recommendation is purged, with the link set to null.
