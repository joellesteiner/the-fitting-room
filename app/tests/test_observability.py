"""Tests for request logging and metrics (issue #9).

The unit tests check the helpers on their own. The end to end tests start the real server, send a full
shopper journey full of identifying values, capture every log line and check that none of them appears.
"""
import contextlib
import io
import json
import re
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import observability
from observability import LOG_FIELDS, Metrics, log_line, route_name
from server import Handler

RIGID = 'classic straight leg rigid non stretch jeans'
STRETCH = 'super stretch skinny jeans'
LOGGER = 'fitting_room.requests'


class RouteNames(unittest.TestCase):
    def test_known_routes_are_kept(self):
        self.assertEqual(route_name('/api/recommend'), '/api/recommend')
        self.assertEqual(route_name('/'), '/')

    def test_every_api_route_in_the_server_has_a_name(self):
        # A route missing from KNOWN_ROUTES is logged as /api/other, which hides it in the logs.
        # Read every '/api/...' address written in server.py, so a new route cannot be forgotten.
        source = (Path(observability.__file__).parent / 'server.py').read_text(encoding='utf-8')
        routes = set(re.findall(r"'(/api/[a-z]+)'", source))
        self.assertIn('/api/search', routes)
        self.assertEqual(routes - observability.KNOWN_ROUTES, set())

    def test_query_string_and_fragment_are_dropped(self):
        self.assertEqual(route_name('/api/wardrobe?email=jane@example.com'), '/api/wardrobe')
        self.assertEqual(route_name('/#size=28'), '/')

    def test_unknown_paths_collapse_to_fixed_names(self):
        self.assertEqual(route_name('/api/users/jane'), '/api/other')
        self.assertEqual(route_name('/data/fitting_room.db'), 'other')
        # An encoded newline cannot write a fake second line into the log.
        self.assertEqual(route_name('/admin%0A127.0.0.1 - - FAKE'), 'other')

    def test_found_front_end_files_are_grouped_as_static(self):
        self.assertEqual(route_name('/fonts/body.woff2', 200), 'static')
        self.assertEqual(route_name('/fonts/missing.woff2', 404), 'other')
        self.assertEqual(route_name('/api/users/jane', 200), '/api/other')


class LogLines(unittest.TestCase):
    def test_line_has_exactly_the_allowed_fields(self):
        record = json.loads(log_line('POST', '/api/report', 200, 3.14159, 'report_tight'))
        self.assertEqual(set(record), set(LOG_FIELDS))
        self.assertEqual(record['duration_ms'], 3.1)
        self.assertRegex(record['time'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')   # whole seconds, UTC

    def test_unexpected_method_is_not_written_out(self):
        record = json.loads(log_line('BREW', '/', 501, 1.0))
        self.assertEqual(record['method'], 'other')

    def test_error_line_keeps_only_the_type_of_error(self):
        # A connection error's message can name the client address; only its type is written.
        record = json.loads(observability.error_line(ConnectionResetError("peer ('203.0.113.9', 5000) reset")))
        self.assertEqual(set(record), {'time', 'event', 'error'})
        self.assertEqual(record['error'], 'ConnectionResetError')
        self.assertNotIn('203.0.113.9', json.dumps(record))


class Counters(unittest.TestCase):
    def test_snapshot_counts_and_abstention_rate(self):
        m = Metrics()
        m.record('/api/recommend', 200, 5.0, 'recommend')
        m.record('/api/recommend', 200, 9.0, 'abstain')
        m.record('/api/recommend', 200, 7.0, 'abstain')
        m.record('/api/report?x=1', 400, 1.0)
        snap = m.snapshot()
        self.assertEqual(snap['requests'], {'/api/recommend': 3, '/api/report': 1})
        self.assertEqual(snap['statuses'], {'2xx': 3, '4xx': 1})
        self.assertEqual(snap['outcomes'], {'recommend': 1, 'abstain': 2})
        self.assertEqual(snap['abstention_rate'], 0.667)
        self.assertEqual(snap['slowest_ms']['/api/recommend'], 9.0)

    def test_no_recommendations_means_no_rate(self):
        self.assertIsNone(Metrics().snapshot()['abstention_rate'])

    def test_counts_are_not_lost_across_threads(self):
        # A smoke test only. In standard Python a lost update is rare even without the lock, so this
        # passes without it too; it would catch a lock that blocks or a counter that resets.
        m = Metrics()

        def work():
            for _ in range(2000):
                m.record('/api/health', 200, 1.0)

        threads = [threading.Thread(target=work) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(m.snapshot()['requests']['/api/health'], 16000)


class ServerLogs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        Handler.db_path = Path(cls.tmp.name) / 'test.db'
        cls.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.base = f'http://127.0.0.1:{cls.httpd.server_address[1]}'
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        Handler.metrics = Metrics()     # fresh counters for each test

    def call(self, method, path, body=None, shopper=None):
        headers = {'Content-Type': 'application/json', 'User-Agent': 'TestBrowser/1.0 (Jane Doe laptop)'}
        if shopper is not None:
            headers['X-Shopper-Id'] = shopper
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read()
            return e.code, (json.loads(raw) if raw.startswith(b'{') else raw)

    def journey(self):
        """A full shopper journey. Returns every identifying value it sent or received."""
        status, saved = self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': 28, 'feel': -2})
        self.assertEqual(status, 200)
        shopper = saved['shopper_id']
        status, rec = self.call('POST', '/api/recommend', {'owned_size': 28, 'feel': -2, 'intent': 'regular',
                                                           'query': RIGID + ' for my wedding in Leeds'}, shopper)
        self.assertEqual(status, 200)
        self.call('POST', '/api/report', {'recommendation_id': rec['recommendation_id'], 'worn': 29,
                                          'report': 'tight'}, shopper)
        self.call('GET', '/api/wardrobe?email=jane.doe@example.com', shopper=shopper)
        self.call('GET', '/api/wardrobe', shopper=shopper)
        return [shopper, rec['recommendation_id'], 'wedding', 'Leeds', 'jane.doe', 'example.com', 'Jane Doe',
                '127.0.0.1', 'TestBrowser']

    def test_logs_hold_no_personal_data(self):
        with self.assertLogs(LOGGER, level='INFO') as captured:
            secrets = self.journey()
        lines = [r.getMessage() for r in captured.records]
        self.assertIn('POST', lines[0])
        self.assertEqual(len(lines), 5)       # one line per request, no extra free text lines
        everything = '\n'.join(lines)
        for value in secrets:
            self.assertNotIn(value, everything)
        for line in lines:
            self.assertEqual(set(json.loads(line)), set(LOG_FIELDS))

    def test_nothing_else_is_written_to_stderr(self):
        # The standard library handler writes the client IP address and full path to stderr by default.
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertLogs(LOGGER, level='INFO'):
            self.journey()
            self.call('GET', '/no/such/file')
        self.assertEqual(stderr.getvalue(), '')

    def test_logs_say_what_happened(self):
        with self.assertLogs(LOGGER, level='INFO') as captured:
            self.journey()
        records = [json.loads(r.getMessage()) for r in captured.records]
        self.assertEqual([(r['method'], r['route'], r['status'], r['outcome']) for r in records], [
            ('POST', '/api/wardrobe', 200, 'wardrobe_saved'),
            ('POST', '/api/recommend', 200, 'recommend'),
            ('POST', '/api/report', 200, 'report_tight'),
            ('GET', '/api/wardrobe', 404, None),   # the query string makes it a static file lookup
            ('GET', '/api/wardrobe', 200, None),
        ])

    def test_crafted_path_writes_one_line_with_a_fixed_route(self):
        with self.assertLogs(LOGGER, level='INFO') as captured:
            self.call('GET', '/admin%0A127.0.0.1%20-%20-%20FAKE%20LINE')
        self.assertEqual(len(captured.records), 1)
        record = json.loads(captured.records[0].getMessage())
        self.assertEqual((record['route'], record['status']), ('other', 404))

    def test_metrics_count_recommendations_and_abstentions(self):
        body = {'owned_size': 28, 'feel': -2, 'intent': 'regular'}
        self.assertEqual(self.call('POST', '/api/recommend', {**body, 'query': RIGID})[1]['decision'], 'recommend')
        self.assertEqual(self.call('POST', '/api/recommend', {**body, 'query': STRETCH})[1]['decision'], 'abstain')
        self.assertEqual(self.call('POST', '/api/recommend', {**body, 'query': STRETCH})[1]['decision'], 'abstain')
        self.call('POST', '/api/report', {'recommendation_id': 'x' * 22, 'worn': 29, 'report': 'tight'})
        status, snap = self.call('GET', '/api/metrics')
        self.assertEqual(status, 200)
        self.assertEqual(snap['outcomes'], {'recommend': 1, 'abstain': 2})
        self.assertEqual(snap['abstention_rate'], 0.667)
        self.assertEqual(snap['requests']['/api/recommend'], 3)
        self.assertEqual(snap['statuses'], {'2xx': 3, '4xx': 1})   # the metrics request itself is not counted yet

    def test_failed_request_counts_as_an_error_not_a_success(self):
        # The pair is saved, then reading the wardrobe back fails. The action has already set its outcome
        # by then, so this checks that an error reply clears it.
        with mock.patch('storage.list_wardrobe', side_effect=sqlite3.OperationalError('no such table: x')):
            status, body = self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': 28, 'feel': -2})
        self.assertEqual((status, body), (500, {'error': 'Storage error'}))
        snap = self.call('GET', '/api/metrics')[1]
        self.assertEqual(snap['statuses'].get('5xx'), 1)
        self.assertEqual(snap['outcomes'], {})

    def test_delete_my_data_is_counted_without_the_id(self):
        shopper = self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': 28, 'feel': -2})[1]['shopper_id']
        with self.assertLogs(LOGGER, level='INFO') as captured:
            self.assertEqual(self.call('DELETE', '/api/shopper', shopper=shopper)[0], 200)
            self.assertEqual(self.call('DELETE', '/api/shopper', shopper=shopper)[0], 404)
        records = [json.loads(r.getMessage()) for r in captured.records]
        self.assertEqual([(r['method'], r['route'], r['status'], r['outcome']) for r in records], [
            ('DELETE', '/api/shopper', 200, 'shopper_deleted'),
            ('DELETE', '/api/shopper', 404, None),          # a second delete finds nothing to remove
        ])
        self.assertNotIn(shopper, '\n'.join(r.getMessage() for r in captured.records))
        self.assertEqual(self.call('GET', '/api/metrics')[1]['outcomes'].get('shopper_deleted'), 1)

    def test_metrics_hold_no_identifiers(self):
        secrets = self.journey()
        snap = json.dumps(self.call('GET', '/api/metrics')[1])
        for value in secrets:
            self.assertNotIn(value, snap)


if __name__ == '__main__':
    unittest.main()
