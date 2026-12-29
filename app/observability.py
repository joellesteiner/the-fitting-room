"""Request logs and simple metrics that contain no personal data.

Each request produces one JSON log line with a fixed set of fields. Nothing that could identify
a shopper is written: no IP address, no shopper or recommendation ID, no query string, no request
body, no search text and no user agent. Paths are reduced to a fixed list of route names, so a
crafted URL cannot write its own text into the log.

Metrics are counters kept in memory and returned by GET /api/metrics. They are totals since the
server started, so they say how the product is used without saying who used it.
"""
import json
import logging
import threading
import time
from datetime import datetime, timezone

# Every route the app serves on purpose. Any other path is logged as one of the two catch all names.
KNOWN_ROUTES = {'/', '/index.html', '/api/health', '/api/catalogue', '/api/wardrobe', '/api/recommend',
                '/api/report', '/api/shopper', '/api/metrics',
                '/api/brands', '/api/translate', '/api/search'}

# The only fields a log line may have. A test checks every line against this set.
LOG_FIELDS = ('time', 'method', 'route', 'status', 'duration_ms', 'outcome')
KNOWN_METHODS = {'GET', 'HEAD', 'POST', 'DELETE'}

logger = logging.getLogger('fitting_room.requests')


def route_name(path, status=None):
    """Turn a raw request path into one of a fixed set of names.

    Front end files that were found (fonts, images) are grouped as 'static'. Everything else unknown
    becomes 'other' or '/api/other', so a rise in 'other' means someone is probing for files.
    """
    path = path.split('?', 1)[0].split('#', 1)[0]   # drop the query string and fragment
    if path in KNOWN_ROUTES:
        return path
    if path.startswith('/api/'):
        return '/api/other'
    return 'static' if status is not None and status < 400 else 'other'


def log_line(method, path, status, duration_ms, outcome=None):
    """Build the log record for one request as a JSON string."""
    record = {
        # Whole seconds in UTC: enough to line requests up with an incident, no finer.
        'time': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'method': method if method in KNOWN_METHODS else 'other',
        'route': route_name(path, status),
        'status': status,
        'duration_ms': round(duration_ms, 1),
        'outcome': outcome,
    }
    return json.dumps(record)


def error_line(error):
    """Build the log record for a connection that failed outside a normal reply.

    Only the type of error is kept (for example ConnectionResetError). Its message and the traceback
    can hold the client address and file paths, so neither is written.
    """
    return json.dumps({
        'time': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'event': 'connection_error',
        'error': type(error).__name__,
    })


class Metrics:
    """Counters shared by every request thread. The lock stops two threads losing an update."""

    def __init__(self):
        self.lock = threading.Lock()
        self.started = time.time()
        self.requests = {}           # route name to number of requests
        self.statuses = {}           # '2xx', '4xx', '5xx' to number of responses
        self.outcomes = {}           # recommend, abstain, report_tight and so on, to count
        self.slowest_ms = {}         # route name to the slowest response seen

    def record(self, path, status, duration_ms, outcome=None):
        route = route_name(path, status)
        status_class = f'{status // 100}xx'
        with self.lock:
            self.requests[route] = self.requests.get(route, 0) + 1
            self.statuses[status_class] = self.statuses.get(status_class, 0) + 1
            if outcome is not None:
                self.outcomes[outcome] = self.outcomes.get(outcome, 0) + 1
            self.slowest_ms[route] = max(self.slowest_ms.get(route, 0.0), round(duration_ms, 1))

    def snapshot(self):
        with self.lock:
            recommended = self.outcomes.get('recommend', 0)
            abstained = self.outcomes.get('abstain', 0)
            answered = recommended + abstained
            return {
                'uptime_seconds': int(time.time() - self.started),
                'requests': dict(self.requests),
                'statuses': dict(self.statuses),
                'outcomes': dict(self.outcomes),
                # The share of recommendation requests where the model chose not to answer.
                'abstention_rate': round(abstained / answered, 3) if answered else None,
                'slowest_ms': dict(self.slowest_ms),
            }
