# ADR 0005: Log requests and count outcomes without personal data

**Status:** Proposed, 30 November 2026

## Context

The server used the default access log from Python's `http.server`. It writes a free text line to stderr for every request with the client IP address, the time to the second and the full request path, query string included, plus a second line for every error. An IP address can be personal data under UK GDPR, and a query string can carry anything a client puts in it: sending `GET /api/wardrobe?email=jane.doe@example.com` wrote the email address straight into the log. At the same time the log could not answer the questions that matter for this product: how often the model abstains, how many fit reports come back, how many requests fail, and how slow the server is.

Monitoring is needed for a pilot (the abstention rate is the signal that the model is too unsure to be useful), but OWASP A09 (Security Logging and Monitoring Failures) and the UK GDPR data minimisation principle (Article 5(1)(c)) pull in opposite directions: log enough to operate and investigate, and no more.

## Decision

* Replace the default access log with one JSON line per request with exactly six fields: `time`, `method`, `route`, `status`, `duration_ms`, `outcome`. A test checks every line against this list.
* `time` is whole seconds in UTC. `route` comes from a fixed list of the routes the app serves; the query string is dropped, a front end file that was found (a font or an image) is written as `static`, and any other path is written as `other` or `/api/other`, so a rise in `other` points to someone probing for files. `method` outside GET, HEAD, POST and DELETE is written as `other`. So no request can put its own text into the log, which also rules out forged log lines.
* `outcome` says what the request achieved, from a fixed set: `recommend`, `abstain`, `report_tight`, `report_right`, `report_loose`, `wardrobe_saved`, `shopper_deleted`. A request that fails has no outcome, even if it failed after the work started.
* Never written: IP address, shopper ID, recommendation ID, request body, search text, sizes, user agent. The default free text messages are switched off.
* Keep counters in memory (one shared object with a lock, since requests run on separate threads) and return them from `GET /api/metrics`: requests per route, responses by status class, outcomes, abstention rate and the slowest response per route.
* Use the standard library only (`logging`, `json`, `threading`). Logs go to standard output, so whoever runs the server chooses where they are kept.

## Consequences

* An operator can see the abstention rate and the error rate and spot a slow route without being able to tell who did what. This supports criterion C3 (confidence honest enough to know when not to answer) during a pilot.
* Logs cannot be used to trace a single shopper's activity. That is the intent, but it also means an abuse report about one shopper cannot be investigated from logs alone; the database is the record of what a shopper saved.
* Metrics reset when the server restarts and are not shared between processes. Fine for one process; a pilot with several would export them to a monitoring system (for example Prometheus) instead.
* `GET /api/metrics` needs no shopper ID. The counts hold no personal data, and the server only listens on 127.0.0.1, but a deployed version should put it behind authentication or an internal network, because usage figures are commercially sensitive.
* The duration is measured up to the point the reply headers are sent, not until the last byte reaches the browser.
* Log retention is not set by the app. Because the lines hold no personal data, the UK GDPR storage limitation principle does not force a short period, but a pilot should still pick one (for example 90 days) in its logging policy.

## Alternatives considered

* **Keep the default log and add a filter for IDs and emails.** Rejected: a deny list only removes what someone thought of in advance. A fixed allow list of fields and routes cannot leak what it never writes.
* **Hash or truncate the IP address** (for example keep the first three parts) to count unique visitors. Rejected for now: a hashed IP is still pseudonymous personal data under UK GDPR, and the product does not need visitor counts to answer its questions.
* **OpenTelemetry or a Prometheus client library.** Rejected for the prototype: both are new dependencies and need a collector to be useful. The counters here are named so they can move to either later.
* **Log shopper IDs to follow a journey from recommendation to fit report.** Rejected: that link is already in the database for shoppers who chose to save, and putting it in logs would create a second copy that "Delete my data" (#5) does not reach.
