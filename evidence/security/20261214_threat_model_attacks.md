# Threat model attacks, before and after (14 Dec 2026)

Issue #6. Every threat in [`docs/security/threat_model.md`](../../docs/security/threat_model.md) was tried against the running server. This file records the attacks that found something new (T8, T10, T11, T16) and the one existing protection that now has a test (T7).

**Before** is `main` at commit b4dfa1d. **After** is branch `feat/6-threat-model-dpia`. Both were started with `python server.py` and a fresh database. Raw requests were sent from a small Python socket script, because curl and browsers refuse to send a negative Content-Length; the others were sent with curl. Responses are copied exactly; dates are as recorded. The matching tests are in `app/tests/test_threats.py`: seven of its tests fail against the before code (13 failing checks counting sub tests).

## T10 Request size limit skipped with a negative Content-Length

The server refuses bodies over 10,000 bytes, but `int('-1')` is valid Python, and reading minus one bytes means "read until the client stops".

Request (20,000,017 byte body, then the client closes its sending side):

```
POST /api/search HTTP/1.1
Host: 127.0.0.1:8799
Content-Type: application/json
Content-Length: -1

{"query": "slim"}                    ... followed by 20,000,000 spaces
```

**Before:** the whole 20 MB was read into memory and answered.

```
HTTP/1.0 200 OK
Server: SimpleHTTP/0.6 Python/3.13.18
Date: Mon, 14 Dec 2026 20:18:46 GMT
Content-Type: application/json
Content-Length: 362

{"query": "slim", "matched": true, "results": [{"id": "724", "name": "724™ High Rise Straight", "score": 0.196}, ...
```

**After:** refused from the headers alone. The server stopped reading at once; the sending script hit a broken pipe after about 2 MB, which was only the operating system's buffers filling.

```
HTTP/1.0 400 Bad Request
Server: TheFittingRoom
Date: Mon, 14 Dec 2026 20:29:01 GMT
Content-Type: application/json
Cache-Control: no-store
Content-Length: 35
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer

{"error": "Invalid Content-Length"}
```

## T11 A request that never finishes holds a thread

Request: headers promising 100 bytes, then only 8 bytes of body, then silence.

```
POST /api/search HTTP/1.1
Host: 127.0.0.1:8799
Content-Type: application/json
Content-Length: 100

{"query"
```

**Before:** no reply; the connection was still open when the script gave up after 20 seconds. Each such connection keeps one server thread waiting for ever.

```
[no reply within 20 seconds, connection still open]
```

**After:** the server gave up after its 10 second limit and closed the connection. Server log line: `"status": 400, "duration_ms": 10010.3`.

```
HTTP/1.0 400 Bad Request
Server: TheFittingRoom
Date: Mon, 14 Dec 2026 20:28:55 GMT
Content-Type: application/json
Cache-Control: no-store
Content-Length: 48
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer

{"error": "Request body did not arrive in time"}
```

Limitation: a client that sends one byte every few seconds resets the 10 second clock each time. That residual risk is scored Medium and needs a reverse proxy in a pilot.

## T8 Software version in every reply, and no caching rule

`curl -i http://127.0.0.1:8799/api/health`

**Before:**

```
HTTP/1.0 200 OK
Server: SimpleHTTP/0.6 Python/3.13.18
Date: Mon, 14 Dec 2026 20:28:42 GMT
Content-Type: application/json
Content-Length: 34

{"ok": true, "catalogue_count": 5}
```

**After:** no version, no caching of API replies, and the T9 headers on every reply, page included (`curl -I /` gives the same three headers).

```
HTTP/1.0 200 OK
Server: TheFittingRoom
Date: Mon, 14 Dec 2026 20:28:45 GMT
Content-Type: application/json
Cache-Control: no-store
Content-Length: 34
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer

{"ok": true, "catalogue_count": 5}
```

## T16 Client address written to the server output

Twenty requests for the page, each followed at once by a connection reset (SO_LINGER set to 0), as a careless or hostile client could do.

**Before:** the standard library printed the client's address and port with a full traceback, against ADR 0005's promise that the output holds no IP addresses.

```
----------------------------------------
Exception occurred during processing of request from ('127.0.0.1', 58238)
Traceback (most recent call last):
  ...
ConnectionResetError: [Errno 104] Connection reset by peer
```

**After:** one JSON line per failed connection, holding only the error type. Searching the output for `127.0.0.1'` and `Traceback` found nothing.

```
{"time": "2026-12-14T20:41:09Z", "method": "GET", "route": "/index.html", "status": 200, "duration_ms": 0.3, "outcome": null}
{"time": "2026-12-14T20:41:09Z", "event": "connection_error", "error": "ConnectionResetError"}
```

## T7 Another site asking to send the shopper header (already protected)

A browser sends this preflight before another website may call DELETE with `X-Shopper-Id`.

```
curl -i -X OPTIONS http://127.0.0.1:8799/api/shopper -H 'Origin: https://attacker.example' -H 'Access-Control-Request-Method: DELETE' -H 'Access-Control-Request-Headers: x-shopper-id'
```

**Before and after** the reply is the same: 501 and no `Access-Control-Allow-Origin` header, so the browser refuses to send the real request. The new test keeps it that way.

```
HTTP/1.0 501 Unsupported method ('OPTIONS')
Server: TheFittingRoom
Connection: close
Content-Type: text/html;charset=utf-8
Content-Length: 360
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer
```

## Normal use still works (after)

* Headless browser: page loaded, Find my size answered (`POST /api/recommend 200`), no page errors. The only 404 is the optional real photo `img/501.jpg`, which the page falls back from by design.
* curl: save a pair, then `DELETE /api/shopper` returned `{"deleted": {"shoppers": 1, "owned_pairs": 1, "fit_reports": 0, "recommendations": 0}}` with `Cache-Control: no-store`.
