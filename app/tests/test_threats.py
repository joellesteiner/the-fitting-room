"""Attack tests for the threat model (issue #6, docs/security/threat_model.md).

Each test runs one attack from the threat register against the real server and checks that it fails.
The threat ID at the start of each test name links it to its row in docs/security/risk_register.csv.
Some attacks need a malformed request that urllib refuses to send, so those use a raw socket.
"""
import contextlib
import hashlib
import io
import json
import re
import socket
import struct
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from server import Handler, PUBLIC, SECURITY_HEADERS, Server

SENSOR_FILE = Path(__file__).resolve().parent.parent / 'model' / 'sensor_learned.json'
RIGID = 'classic straight leg rigid non stretch jeans'
ASK = {'owned_size': 28, 'feel': -2, 'intent': 'regular', 'query': RIGID}


class Threats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        Handler.db_path = Path(cls.tmp.name) / 'test.db'
        cls.httpd = Server(('127.0.0.1', 0), Handler)   # port 0 means any free port
        cls.port = cls.httpd.server_address[1]
        cls.base = f'http://127.0.0.1:{cls.port}'
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def call(self, method, path, body=None, headers=None):
        """Send a normal request; return status, reply headers and the parsed JSON body (or None)."""
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={'Content-Type': 'application/json', **(headers or {})})
        try:
            with urllib.request.urlopen(req) as r:
                raw, status, reply_headers = r.read(), r.status, r.headers
        except urllib.error.HTTPError as e:
            raw, status, reply_headers = e.read(), e.code, e.headers
        try:
            return status, reply_headers, json.loads(raw)
        except ValueError:
            return status, reply_headers, None

    def raw(self, request_bytes, finish_sending=True, wait=5.0):
        """Send bytes on a plain socket and return (reply bytes, seconds until the server closed)."""
        started = time.monotonic()
        with socket.create_connection(('127.0.0.1', self.port)) as s:
            s.sendall(request_bytes)
            if finish_sending:
                s.shutdown(socket.SHUT_WR)       # tell the server nothing more is coming
            s.settimeout(wait)
            reply = b''
            try:
                while chunk := s.recv(65536):
                    reply += chunk
            except socket.timeout:
                self.fail(f'The server kept the connection open for more than {wait} seconds')
        return reply, time.monotonic() - started

    def search_request(self, length_header, body):
        return (b'POST /api/search HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n'
                b'Content-Length: ' + length_header + b'\r\n\r\n' + body)

    # ---- T10 Denial of service: a body bigger than the limit ----

    # The refusal tests send the headers but no body. A server that refuses a request closes the connection
    # without reading the body, and closing with unread bytes makes the operating system reset the
    # connection, which can throw away the reply before the test reads it. The refusal must happen before
    # any body is read, so the body is not needed to prove it. The full 20 MB attack is recorded in
    # evidence/security/20261214_threat_model_attacks.md.

    def test_t10_negative_content_length_cannot_skip_the_size_limit(self):
        # Before the fix '-1' made the server read until the client stopped, whatever the size limit said.
        reply, _ = self.raw(self.search_request(b'-1', b''))
        self.assertTrue(reply.startswith(b'HTTP/1.0 400'), reply[:60])
        self.assertIn(b'Invalid Content-Length', reply)

    def test_t10_content_length_that_is_not_a_whole_number_is_refused(self):
        # int() would accept '+20' and ' 20 ', but spaces around a header value are removed by the header
        # parser anyway, so only the sign, other notations and a non ASCII digit (superscript two) are tried.
        for value in (b'+20', b'-0', b'1e3', b'0x10', b'\xc2\xb2'):
            with self.subTest(value=value):
                reply, _ = self.raw(self.search_request(value, b''))
                self.assertTrue(reply.startswith(b'HTTP/1.0 400'), reply[:60])

    def test_t10_body_over_the_limit_is_refused_before_it_is_read(self):
        reply, _ = self.raw(self.search_request(b'20017', b''))
        self.assertTrue(reply.startswith(b'HTTP/1.0 400'), reply[:60])
        self.assertIn(b'Request too large', reply)

    def test_t10_an_honest_request_still_works(self):
        body = b'{"query": "slim"}'
        reply, _ = self.raw(self.search_request(str(len(body)).encode(), body))
        self.assertTrue(reply.startswith(b'HTTP/1.0 200'), reply[:60])

    # ---- T11 Denial of service: a client that stops sending holds a thread ----

    def test_t11_a_body_that_never_arrives_is_given_up_on(self):
        # Promise 100 bytes, send 8, then go quiet. Before the fix the server waited for ever.
        with mock.patch.object(Handler, 'timeout', 1):
            reply, seconds = self.raw(self.search_request(b'100', b'{"query"'), finish_sending=False)
        self.assertTrue(reply.startswith(b'HTTP/1.0 400'), reply[:60])
        self.assertIn(b'did not arrive in time', reply)
        self.assertLess(seconds, 4)

    def test_t11_a_connection_that_sends_nothing_is_closed(self):
        with mock.patch.object(Handler, 'timeout', 1):
            reply, seconds = self.raw(b'', finish_sending=False)
        self.assertEqual(reply, b'')
        self.assertLess(seconds, 4)

    def test_t11_the_real_time_limit_is_short(self):
        self.assertIsNotNone(Handler.timeout)
        self.assertLessEqual(Handler.timeout, 30)

    # ---- T8 Information disclosure: software versions and caching ----

    def test_t8_server_header_does_not_name_the_python_version(self):
        status, headers, _ = self.call('GET', '/api/health')
        self.assertEqual(status, 200)
        self.assertEqual(headers['Server'], 'TheFittingRoom')
        self.assertNotIn('Python', headers['Server'])

    def test_t8_api_replies_are_not_kept_by_the_browser(self):
        for method, path in (('GET', '/api/health'), ('GET', '/api/wardrobe'), ('POST', '/api/search')):
            with self.subTest(path=path):
                _, headers, _ = self.call(method, path, {'query': 'slim'} if method == 'POST' else None)
                self.assertEqual(headers['Cache-Control'], 'no-store')

    # ---- T9 Cross site scripting and framing ----

    def test_t9_security_headers_on_pages_api_replies_and_errors(self):
        for path in ('/', '/index.html', '/api/health', '/no-such-page', '/api/wardrobe'):
            with self.subTest(path=path):
                _, headers, _ = self.call('GET', path)
                for name, value in SECURITY_HEADERS.items():
                    self.assertEqual(headers[name], value)

    def test_t9_front_end_never_puts_text_into_the_page_as_html(self):
        # innerHTML turns text into page code, so it may only be given fixed text written in the page
        # itself: an empty string or quoted literals. Anything joined from data (+ or a template string)
        # could carry a script from a product name, a search or a server reply.
        page = (PUBLIC / 'index.html').read_text(encoding='utf-8')
        assignments = re.findall(r'innerHTML\s*=([^;]*);', page)
        self.assertGreater(len(assignments), 5)       # the pattern really finds them
        for right_side in assignments:
            with self.subTest(code=right_side.strip()[:60]):
                self.assertNotIn('+', right_side)
                self.assertNotIn('`', right_side)

    def test_t9_page_loads_no_script_or_style_from_another_site(self):
        # Every script and stylesheet is in the page or in app/static, so a third party server cannot change
        # the code that can read the shopper ID. Ordinary links to other sites (the Levi's chart) are fine.
        page = (PUBLIC / 'index.html').read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'<script[^>]*\bsrc\s*=\s*["\']?(https?:)?//', page))
        self.assertIsNone(re.search(r'<link[^>]*\bhref\s*=\s*["\']?(https?:)?//', page))
        self.assertIsNone(re.search(r'@import|url\(\s*["\']?(https?:)?//', page))

    # ---- T7 Cross site request forgery ----

    def test_t7_another_site_cannot_get_permission_to_send_the_shopper_header(self):
        # A browser asks first (a preflight) before another site may send X-Shopper-Id or DELETE.
        # The server does not answer OPTIONS, so the browser never sends the real request.
        status, headers, _ = self.call('OPTIONS', '/api/shopper', headers={
            'Origin': 'https://attacker.example', 'Access-Control-Request-Method': 'DELETE',
            'Access-Control-Request-Headers': 'x-shopper-id'})
        self.assertEqual(status, 501)
        self.assertIsNone(headers['Access-Control-Allow-Origin'])
        self.assertIsNone(headers['Access-Control-Allow-Headers'])

    # ---- T12 Model poisoning through fake fit reports ----

    def test_t12_a_flood_of_fit_reports_does_not_change_the_model(self):
        sensor_before = hashlib.sha256(SENSOR_FILE.read_bytes()).hexdigest()
        _, _, first = self.call('POST', '/api/recommend', ASK)
        _, _, saved = self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': 28, 'feel': 0})
        shopper = {'X-Shopper-Id': saved['shopper_id']}
        # Thirty recommendations, each reported as far too tight in the smallest size.
        for _ in range(30):
            _, _, rec = self.call('POST', '/api/recommend', ASK, shopper)
            status, _, _ = self.call('POST', '/api/report', {'recommendation_id': rec['recommendation_id'],
                                                            'worn': 24, 'report': 'tight'}, shopper)
            self.assertEqual(status, 200)
        _, _, after = self.call('POST', '/api/recommend', ASK)
        # The next shopper gets exactly the same answer, and the learned model file is untouched.
        self.assertEqual(after['belief'], first['belief'])
        self.assertEqual(after['size_num'], first['size_num'])
        self.assertEqual(hashlib.sha256(SENSOR_FILE.read_bytes()).hexdigest(), sensor_before)

    # ---- T16 Logs: a dropped connection must not write the client's address ----

    def test_t16_reset_connections_leave_no_address_or_traceback_in_the_output(self):
        # Send a request, then reset the connection at once (SO_LINGER 0) so the server's read or reply
        # fails. Before the fix, the standard library printed the client's IP address and a traceback.
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertLogs('fitting_room.requests', 'INFO') as logs:
            for _ in range(20):
                s = socket.create_connection(('127.0.0.1', self.port))
                s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
                s.sendall(b'GET /index.html HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n')
                s.close()
            self.call('GET', '/api/health')    # at least one ordinary line, and time for the threads to finish
            time.sleep(0.5)
        everything = stderr.getvalue() + '\n'.join(r.getMessage() for r in logs.records)
        self.assertNotIn('127.0.0.1', everything)
        self.assertNotIn('Traceback', everything)
        for record in logs.records:
            line = json.loads(record.getMessage())      # every line is still one JSON object
            if 'event' in line:
                self.assertEqual(set(line), {'time', 'event', 'error'})


if __name__ == '__main__':
    unittest.main()
