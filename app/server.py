from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from contextlib import closing
from pathlib import Path
import json
import logging
import os
import re
import sqlite3
import sys
import time

import brand_sizing
import observability
import storage
from recommendation_engine import recommend, report, rank, CATALOG, CHART, WAIST, RETRIEVAL_MIN

ROOT = Path(__file__).parent
# The web root. Only files in this folder can be fetched by a browser. The database in app/data,
# the source code and the tests sit outside it, so the static file handler cannot reach them.
PUBLIC = ROOT / 'static'
PRODUCT_IDS = {p['id'] for p in CATALOG}
# The shopper ID is sent in a header, not the URL, so it does not end up in browser history or access logs.
SHOPPER_HEADER = 'X-Shopper-Id'
# IDs made by storage.create_shopper and storage.save_recommendation are URL safe base64.
# Anything else is refused before it reaches the database.
ID_PATTERN = re.compile(r'^[A-Za-z0-9_-]{16,64}$')
# Data minimisation: each endpoint lists the only fields it accepts, and a request carrying anything
# else is refused with 400. So the server cannot quietly receive height, weight, a date of birth or any
# other body or identity data, even if a future front end, or someone calling the API directly, sends it.
RECOMMEND_FIELDS = {'owned_size', 'feel', 'intent', 'query'}
WARDROBE_FIELDS = {'product_id', 'size', 'feel'}
SEARCH_FIELDS = {'query'}
# The belief is deliberately not a report field: the server applies the report to its own stored copy,
# so the browser cannot choose the probabilities.
REPORT_FIELDS = {'recommendation_id', 'worn', 'report'}
# A cross brand question carries only two brand names, a size label and how that size fits.
TRANSLATE_FIELDS = {'from_brand', 'from_size', 'feel', 'to_brand'}
# The largest request body the API reads. Every real request is a few hundred bytes.
MAX_BODY_BYTES = 10000
# Sent with every reply, page or API (threat model T8 and T9, docs/security/threat_model.md):
# nosniff stops a browser guessing a different file type, DENY stops another site showing the
# shop inside a frame to trick a click on Delete my data, and no-referrer keeps page addresses
# out of requests to other sites.
SECURITY_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
}


class Server(ThreadingHTTPServer):
    """The standard threaded server with one change: a failed connection is logged without its address."""

    def handle_error(self, request, client_address):
        # The default prints "Exception occurred during processing of request from ('IP', port)" and a full
        # traceback to stderr. A client that resets its connection triggers it, so anyone could write IP
        # addresses into the server output, which ADR 0005 promises never happens (threat model T16).
        observability.logger.warning(observability.error_line(sys.exc_info()[1]))


class UnknownShopper(Exception):
    pass


class UnknownRecommendation(Exception):
    pass


def is_whole_number(value):
    # In Python True and False count as int (True == 1), so they are ruled out explicitly.
    return isinstance(value, int) and not isinstance(value, bool)


class Handler(SimpleHTTPRequestHandler):
    db_path = storage.DEFAULT_DB
    # One set of counters for the whole server, shared by every request thread.
    metrics = observability.Metrics()
    # Threat model T11: without a time limit, a client that opens a connection and never finishes
    # its request holds a server thread for ever. With it, a socket that stays silent for this many
    # seconds is closed. The standard library applies it in StreamRequestHandler.setup.
    timeout = 10

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(PUBLIC), **kw)

    def version_string(self):
        # The default Server header names the Python version, which tells an attacker which known
        # flaws to try (threat model T8). The product name is enough.
        return 'TheFittingRoom'

    def end_headers(self):
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def handle_one_request(self):
        # Start the clock and clear the outcome before each request; log_request reads both.
        self.started = time.perf_counter()
        self.outcome = None
        super().handle_one_request()

    def log_request(self, code='-', size='-'):
        # Called by send_response for every reply, including errors. Replaces the default access log,
        # which writes the client IP address and the full path, query string included.
        try:
            status = int(code)
        except (TypeError, ValueError):
            return
        duration_ms = (time.perf_counter() - self.started) * 1000
        # A malformed request line can fail before the method and path are known.
        method, path = getattr(self, 'command', None), getattr(self, 'path', '')
        observability.logger.info(observability.log_line(method, path, status, duration_ms, self.outcome))
        self.metrics.record(path, status, duration_ms, self.outcome)

    def log_message(self, format, *args):
        # The default writes free text with the client IP address to stderr. Every reply is already
        # logged by log_request above without personal data, so these extra messages are dropped.
        pass

    def list_directory(self, path):
        # Never show a folder listing; a missing page is just a 404.
        self.send_error(404, 'Not found')
        return None

    def reply(self, status, obj):
        raw = json.dumps(obj).encode()
        if status != 200:
            # A failed request counts as an error in the metrics, never as a recommendation or report,
            # even if the action set an outcome before it failed.
            self.outcome = None
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        # API replies can hold a shopper's wardrobe, so a shared computer's browser must not keep a copy.
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def shopper_id(self, required):
        """Read and check the shopper ID header. Returns None if it is absent and not required."""
        value = self.headers.get(SHOPPER_HEADER)
        if value is None:
            if required:
                raise ValueError('Missing shopper ID')
            return None
        if not ID_PATTERN.fullmatch(value):
            raise ValueError('Invalid shopper ID')
        return value

    def handle_api(self, action):
        """Run one API action and turn its outcome or error into a JSON reply."""
        try:
            return self.reply(200, action())
        except UnknownShopper:
            return self.reply(404, {'error': 'Unknown shopper ID'})
        except UnknownRecommendation:
            return self.reply(404, {'error': 'Unknown recommendation'})
        except sqlite3.Error:
            # Never send database error text to the browser: it can reveal table and column names.
            return self.reply(500, {'error': 'Storage error'})
        except Exception as e:
            return self.reply(400, {'error': str(e)})

    def read_json(self, allowed):
        """Read the JSON body and refuse it if it has any field outside the allowed set."""
        # Threat model T10: int() accepts '-1', and reading -1 bytes means "read until the client stops",
        # which skipped the size limit entirely (a 20 MB body was read on 14 Dec). So the header must be
        # plain digits, and the limit is checked before anything is read.
        length = self.headers.get('Content-Length', '0')
        if not (length.isascii() and length.isdigit()):
            raise ValueError('Invalid Content-Length')
        n = int(length)
        if n > MAX_BODY_BYTES:
            raise ValueError('Request too large')
        try:
            body = self.rfile.read(n)
        except TimeoutError:
            # The client promised n bytes and stopped sending (threat model T11).
            raise ValueError('Request body did not arrive in time')
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError('Request body must be a JSON object')
        # Refuse rather than ignore, so a client that sends extra data finds out straight away.
        unexpected = set(data) - allowed
        if unexpected:
            raise ValueError('Unexpected field: ' + ', '.join(sorted(unexpected)))
        return data

    def do_GET(self):
        if self.path == '/api/health':
            return self.reply(200, {'ok': True, 'catalogue_count': len(CATALOG)})
        if self.path == '/api/catalogue':
            return self.reply(200, {'items': CATALOG, 'chart': CHART})
        if self.path == '/api/wardrobe':
            return self.handle_api(self.get_wardrobe)
        if self.path == '/api/metrics':
            return self.reply(200, self.metrics.snapshot())
        if self.path == '/api/brands':
            return self.reply(200, {'brands': brand_sizing.brand_list()})
        return super().do_GET()

    def do_DELETE(self):
        if self.path != '/api/shopper':
            return self.reply(404, {'error': 'Unknown endpoint'})
        return self.handle_api(self.delete_shopper)

    def do_POST(self):
        if self.path == '/api/translate':
            return self.handle_api(self.post_translate)
        actions = {'/api/recommend': self.post_recommend, '/api/report': self.post_report,
                   '/api/wardrobe': self.post_wardrobe, '/api/search': self.post_search}
        if self.path not in actions:
            return self.reply(404, {'error': 'Unknown endpoint'})
        return self.handle_api(actions[self.path])

    # ---- API actions ----

    def post_search(self):
        """Shop search: rank the catalogue against the shopper's own words with the TF IDF matcher."""
        query = self.read_json(SEARCH_FIELDS).get('query')
        if not isinstance(query, str) or len(query) > 200:
            raise ValueError('Describe the style you want in under 200 characters')
        ranked = rank(query)
        return {
            'query': query,
            # False when even the best match is too weak to trust, so the page can say so instead of pretending.
            'matched': ranked[0][1] >= RETRIEVAL_MIN,
            'results': [{'id': p['id'], 'name': p['name'], 'score': round(score, 3)} for p, score in ranked],
        }

    def post_recommend(self):
        data = self.read_json(RECOMMEND_FIELDS)
        shopper = self.shopper_id(required=False)
        result = recommend(data.get('owned_size'), data.get('feel'), data.get('intent'), data.get('query'))
        # Keep the server's own copy of the belief. The browser gets an ID to refer to it, and a copy to draw.
        with closing(storage.connect(self.db_path)) as conn:
            if shopper is not None and not storage.shopper_exists(conn, shopper):
                raise UnknownShopper()
            # Apply the retention period here, where new recommendations are made, so it keeps running
            # however long the server stays up. It is one indexed date comparison, so it costs little.
            storage.purge_old_recommendations(conn)
            result['recommendation_id'] = storage.save_recommendation(conn, shopper, result['product_id'],
                                                                      result['belief'])
        self.outcome = result['decision']          # 'recommend' or 'abstain', counted in the metrics
        return result

    def post_report(self):
        data = self.read_json(REPORT_FIELDS)
        recommendation_id, worn, report_value = data.get('recommendation_id'), data.get('worn'), data.get('report')
        if not isinstance(recommendation_id, str) or not ID_PATTERN.fullmatch(recommendation_id):
            raise ValueError('Invalid recommendation ID')
        if not is_whole_number(worn) or worn not in WAIST:
            raise ValueError('Worn size is outside the published chart range')
        if report_value not in ('tight', 'right', 'loose'):
            raise ValueError('Report must be tight, right or loose')
        shopper = self.shopper_id(required=False)
        with closing(storage.connect(self.db_path)) as conn:
            found = storage.get_recommendation(conn, recommendation_id)
            # A recommendation made for one shopper can only be reported on by that shopper.
            # A wrong owner gets the same reply as a missing ID, so the reply does not reveal that the ID exists.
            if found is None or found['shopper_id'] != shopper:
                raise UnknownRecommendation()
            # Always start from the stored belief, never from the last update, so repeating a report cannot
            # push the belief further and further. The posterior is returned, not saved over the prior.
            result = report(found['belief'], worn, report_value)
            if shopper is not None:
                storage.add_fit_report(conn, shopper, found['product_id'], worn, report_value, recommendation_id)
                result['stored'] = True
        result['recommendation_id'] = recommendation_id
        self.outcome = 'report_' + report_value
        return result

    def post_wardrobe(self):
        data = self.read_json(WARDROBE_FIELDS)
        shopper = self.shopper_id(required=False)
        product_id, size, feel = data.get('product_id'), data.get('size'), data.get('feel')
        # Check every value here, at the edge of the system, before anything touches the database.
        if product_id not in PRODUCT_IDS:
            raise ValueError('Unknown product')
        if not is_whole_number(size) or size not in WAIST:
            raise ValueError('This size is outside the published chart range')
        if not is_whole_number(feel) or feel not in (-2, 0, 2):
            raise ValueError('Invalid saved fit feedback')
        with closing(storage.connect(self.db_path)) as conn:
            if shopper is None:
                shopper = storage.create_shopper(conn)
            elif not storage.shopper_exists(conn, shopper):
                raise UnknownShopper()
            storage.add_owned_pair(conn, shopper, product_id, size, feel)
            self.outcome = 'wardrobe_saved'
            return {'shopper_id': shopper, 'pairs': storage.list_wardrobe(conn, shopper)}

    def get_wardrobe(self):
        shopper = self.shopper_id(required=True)
        with closing(storage.connect(self.db_path)) as conn:
            if not storage.shopper_exists(conn, shopper):
                raise UnknownShopper()
            return {'shopper_id': shopper, 'pairs': storage.list_wardrobe(conn, shopper),
                    'fit_reports': storage.list_fit_reports(conn, shopper)}

    def delete_shopper(self):
        """Right to erasure: delete everything stored under this shopper ID and say what went."""
        shopper = self.shopper_id(required=True)
        with closing(storage.connect(self.db_path)) as conn:
            removed = storage.delete_shopper(conn, shopper)
        if removed['shoppers'] == 0:
            raise UnknownShopper()
        self.outcome = 'shopper_deleted'           # counted, so erasure requests show in the metrics
        return {'deleted': removed}

    def post_translate(self):
        """Cross brand size: nothing is stored, the answer is worked out from the published charts."""
        data = self.read_json(TRANSLATE_FIELDS)
        result = brand_sizing.translate(data.get('from_brand'), data.get('from_size'), data.get('feel'),
                                        data.get('to_brand'))
        self.outcome = 'brand_' + result['decision']    # brand_recommend or brand_abstain
        return result


if __name__ == '__main__':
    # Request logs go to standard output as one JSON object per line; the message is the whole line.
    logging.basicConfig(level=logging.INFO, format='%(message)s', stream=sys.stdout)
    Handler.db_path = Path(os.environ.get('FITTING_ROOM_DB', storage.DEFAULT_DB))
    print('The Fitting Room: http://127.0.0.1:8799', flush=True)
    print(f'Database: {Handler.db_path}', flush=True)
    Server(('127.0.0.1', 8799), Handler).serve_forever()
