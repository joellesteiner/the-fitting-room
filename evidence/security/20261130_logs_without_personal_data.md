# Request logs no longer hold personal data, and outcomes are counted

**Date:** 30 November 2026
**Issue:** #9 (risk R3, personal data; observability)
**Frameworks:** OWASP Top 10 (2021) A09 Security Logging and Monitoring Failures; UK GDPR Article 5(1)(c) data minimisation; ICO guidance that online identifiers such as IP addresses can be personal data

## Set up

Server started from `app/` with `FITTING_ROOM_DB` pointing to a new temporary file. The same requests were sent with curl to `main` (before) and to `feat/9-logging-metrics` (after). The shopper and recommendation IDs are random test values and the email address is invented. Nothing below is edited apart from removing the curl command echoes and replacing the temporary database path with `<temporary file>`.

Requests sent, in order:

```
POST /api/wardrobe   {"product_id":"501","size":28,"feel":-2}                      (creates a shopper ID)
POST /api/recommend  X-Shopper-Id: <id>  {"owned_size":28,"feel":-2,"intent":"regular","query":"jeans for my wedding in Leeds"}
GET  /api/wardrobe?email=jane.doe@example.com   X-Shopper-Id: <id>
GET  /admin%0A127.0.0.1%20-%20-%20FAKE%20LINE                                      (a crafted path)
GET  /api/metrics
```

The after run also sent one recommendation that the model abstains on (`"query":"super stretch skinny jeans"`), so the abstention count can be seen.

## Before: main at commit b0f2ed1 (after PR #18)

Everything the server wrote to stderr:

```
127.0.0.1 - - [30/Nov/2026 21:03:09] "POST /api/wardrobe HTTP/1.1" 200 -
127.0.0.1 - - [30/Nov/2026 21:03:09] "POST /api/recommend HTTP/1.1" 200 -
127.0.0.1 - - [30/Nov/2026 21:03:09] code 404, message File not found
127.0.0.1 - - [30/Nov/2026 21:03:09] "GET /api/wardrobe?email=jane.doe@example.com HTTP/1.1" 404 -
127.0.0.1 - - [30/Nov/2026 21:03:09] code 404, message File not found
127.0.0.1 - - [30/Nov/2026 21:03:09] "GET /admin%0A127.0.0.1%20-%20-%20FAKE%20LINE HTTP/1.1" 404 -
127.0.0.1 - - [30/Nov/2026 21:03:09] code 404, message File not found
127.0.0.1 - - [30/Nov/2026 21:03:09] "GET /api/metrics HTTP/1.1" 404 -
```

* Every line starts with the client IP address.
* The email address in the query string is written verbatim.
* Any path a client chooses is written verbatim. Here the newline stayed encoded, so no fake line appeared, but the attacker's text is still in the log.
* Nothing says whether a recommendation was made or the model abstained, and there is no metrics endpoint (404).

## After: feat/9-logging-metrics

Everything the server wrote to stdout (stderr was empty):

```
The Fitting Room: http://127.0.0.1:8799
Database: <temporary file>
{"time": "2026-11-30T21:05:35Z", "method": "POST", "route": "/api/wardrobe", "status": 200, "duration_ms": 7.7, "outcome": "wardrobe_saved"}
{"time": "2026-11-30T21:05:35Z", "method": "POST", "route": "/api/recommend", "status": 200, "duration_ms": 3.3, "outcome": "recommend"}
{"time": "2026-11-30T21:05:35Z", "method": "POST", "route": "/api/recommend", "status": 200, "duration_ms": 2.6, "outcome": "abstain"}
{"time": "2026-11-30T21:05:35Z", "method": "GET", "route": "/api/wardrobe", "status": 404, "duration_ms": 1.8, "outcome": null}
{"time": "2026-11-30T21:05:35Z", "method": "GET", "route": "other", "status": 404, "duration_ms": 0.3, "outcome": null}
{"time": "2026-11-30T21:05:35Z", "method": "GET", "route": "/api/metrics", "status": 200, "duration_ms": 0.1, "outcome": null}
```

Searching both output files for the shopper ID, `wedding`, `jane` and `127.0.0.1` finds one match: the server's own address in the start banner, which is printed before any request.

`GET /api/metrics` (the request just before the one logged last):

```
{
    "uptime_seconds": 1,
    "requests": {"/api/wardrobe": 2, "/api/recommend": 2, "other": 1},
    "statuses": {"2xx": 3, "4xx": 2},
    "outcomes": {"wardrobe_saved": 1, "recommend": 1, "abstain": 1},
    "abstention_rate": 0.5,
    "slowest_ms": {"/api/wardrobe": 7.7, "/api/recommend": 3.3, "other": 0.3}
}
```

## Tests

`app/tests/test_observability.py`, 17 tests. The end to end tests send a full shopper journey containing a shopper ID, a recommendation ID, search text, an email in a query string and a named user agent, then check that none of them appears in any log line or in the metrics, that each line has exactly the six allowed fields, that nothing is written to stderr, and that a failed request is counted as an error rather than a success, and that a delete my data request is counted without its shopper ID.

Each protection was removed in turn to check that a test fails:

| Change made to the code | Test that failed |
| --- | --- |
| Default `log_message` restored (IP and free text to stderr) | `test_nothing_else_is_written_to_stderr` |
| Full path logged instead of the route name | `test_logs_hold_no_personal_data`, `test_crafted_path_writes_one_line_with_a_fixed_route`, `test_logs_say_what_happened` |
| An `ip` field added to each line | `test_logs_hold_no_personal_data`, `test_line_has_exactly_the_allowed_fields` |
| Outcome not cleared when a request fails | `test_failed_request_counts_as_an_error_not_a_success` |
| Lock removed from the counters | None. In standard Python a lost update is rare, so the thread test cannot prove the lock is needed; it stays as a smoke test |

## Residual risk

* `GET /api/metrics` has no authentication. It holds no personal data and the server listens only on 127.0.0.1, but a deployment should restrict it.
* Log retention and storage are left to whoever runs the server.
* A side effect of `/api/wardrobe?...` being routed to the static file handler (a 404) is noted, not changed: query strings are not part of the API.
