"""End to end tests: start the real server on a spare port with a temporary database and send HTTP requests."""
import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from unittest import mock
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import Handler

RIGID = 'classic straight leg rigid non stretch jeans'
# A belief an attacker might send: every probability on W34, whatever really fits.
FORGED = {str(s): (1.0 if s == 34 else 0.0) for s in range(24, 35)}


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        Handler.db_path = Path(cls.tmp.name) / 'test.db'
        Handler.log_message = lambda *a: None          # keep test output quiet
        cls.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)   # port 0 means any free port
        cls.base = f'http://127.0.0.1:{cls.httpd.server_address[1]}'
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def call(self, method, path, body=None, shopper=None):
        headers = {'Content-Type': 'application/json'}
        if shopper is not None:
            headers['X-Shopper-Id'] = shopper
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def save_pair(self, shopper=None, size=28, feel=-2):
        return self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': size, 'feel': feel}, shopper)

    def get_recommendation(self, shopper=None):
        status, rec = self.call('POST', '/api/recommend', {'owned_size': 28, 'feel': -2, 'intent': 'regular',
                                                            'query': RIGID}, shopper)
        self.assertEqual(status, 200)
        return rec

    def send_report(self, rec_id, worn=29, fit='tight', shopper=None, **extra):
        return self.call('POST', '/api/report', {'recommendation_id': rec_id, 'worn': worn, 'report': fit, **extra},
                         shopper)

    # Normal use
    def test_saving_a_pair_creates_a_shopper_and_stores_it(self):
        status, body = self.save_pair()
        self.assertEqual(status, 200)
        self.assertEqual([(p['product_id'], p['size'], p['feel']) for p in body['pairs']], [('501', 28, -2)])
        status, body2 = self.call('GET', '/api/wardrobe', shopper=body['shopper_id'])
        self.assertEqual((status, len(body2['pairs'])), (200, 1))

    def test_second_pair_goes_to_the_same_shopper(self):
        _, first = self.save_pair()
        _, second = self.save_pair(first['shopper_id'], size=30, feel=0)
        self.assertEqual(second['shopper_id'], first['shopper_id'])
        self.assertEqual([p['size'] for p in second['pairs']], [28, 30])

    def test_fit_report_is_stored_for_a_known_shopper(self):
        _, saved = self.save_pair()
        rec = self.get_recommendation(saved['shopper_id'])
        status, rep = self.send_report(rec['recommendation_id'], shopper=saved['shopper_id'])
        self.assertEqual((status, rep['stored']), (200, True))
        _, wardrobe = self.call('GET', '/api/wardrobe', shopper=saved['shopper_id'])
        self.assertEqual([(r['product_id'], r['worn_size'], r['report']) for r in wardrobe['fit_reports']],
                         [(rec['product_id'], 29, 'tight')])

    def test_fit_report_without_a_shopper_still_updates_but_is_not_stored(self):
        rec = self.get_recommendation()
        status, rep = self.send_report(rec['recommendation_id'], fit='right')
        self.assertEqual(status, 200)
        self.assertNotIn('stored', rep)

    # Server side belief (issue #4)
    def test_recommendation_returns_an_id(self):
        rec = self.get_recommendation()
        self.assertRegex(rec['recommendation_id'], r'^[A-Za-z0-9_-]{22}$')

    def test_report_starts_from_the_server_copy_of_the_belief(self):
        rec = self.get_recommendation()
        _, rep = self.send_report(rec['recommendation_id'])
        # Equal up to rounding: the stored belief is rounded to 4 places and the engine renormalises it.
        self.assertEqual(rep['prior'].keys(), rec['belief'].keys())
        for size, p in rec['belief'].items():
            self.assertAlmostEqual(rep['prior'][size], p, delta=0.0005)

    def test_belief_sent_by_the_browser_is_refused(self):
        rec = self.get_recommendation()
        status, body = self.send_report(rec['recommendation_id'], fit='right', belief=FORGED)
        self.assertEqual((status, body), (400, {'error': 'Unexpected field: belief'}))

    def test_product_sent_by_the_browser_is_refused(self):
        # The product now comes from the stored recommendation, so the browser cannot relabel a report.
        rec = self.get_recommendation()
        status, body = self.send_report(rec['recommendation_id'], product_id='ribcage')
        self.assertEqual((status, body), (400, {'error': 'Unexpected field: product_id'}))

    def test_report_without_an_id_is_refused(self):
        status, body = self.call('POST', '/api/report', {'worn': 29, 'report': 'right'})
        self.assertEqual((status, body), (400, {'error': 'Invalid recommendation ID'}))

    def test_made_up_id_is_refused(self):
        status, body = self.send_report('A' * 22)
        self.assertEqual((status, body), (404, {'error': 'Unknown recommendation'}))

    def test_injection_in_recommendation_id_is_refused(self):
        self.get_recommendation()
        for bad in ("x' OR '1'='1", 12345, ['A' * 22], None):
            status, body = self.send_report(bad)
            self.assertEqual((status, body), (400, {'error': 'Invalid recommendation ID'}), bad)

    def test_tampered_id_is_refused(self):
        rec_id = self.get_recommendation()['recommendation_id']
        tampered = rec_id[:-1] + ('A' if rec_id[-1] != 'A' else 'B')
        self.assertEqual(self.send_report(tampered)[0], 404)

    def test_another_shoppers_recommendation_is_refused(self):
        _, alice = self.save_pair()
        _, bob = self.save_pair()
        rec = self.get_recommendation(alice['shopper_id'])
        self.assertEqual(self.send_report(rec['recommendation_id'], shopper=bob['shopper_id'])[0], 404)
        self.assertEqual(self.send_report(rec['recommendation_id'])[0], 404)      # or with no shopper at all
        _, wardrobe = self.call('GET', '/api/wardrobe', shopper=alice['shopper_id'])
        self.assertEqual(wardrobe['fit_reports'], [])

    def test_repeating_a_report_does_not_push_the_belief_further(self):
        rec = self.get_recommendation()
        replies = [self.send_report(rec['recommendation_id'], fit='tight')[1] for _ in range(3)]
        self.assertEqual(replies[0]['belief'], replies[2]['belief'])
        self.assertEqual(replies[0]['prior'], replies[2]['prior'])

    def test_repeating_a_report_stores_it_once(self):
        _, saved = self.save_pair()
        rec = self.get_recommendation(saved['shopper_id'])
        for _ in range(3):
            self.send_report(rec['recommendation_id'], fit='tight', shopper=saved['shopper_id'])
        self.send_report(rec['recommendation_id'], worn=30, fit='right', shopper=saved['shopper_id'])  # a correction
        _, wardrobe = self.call('GET', '/api/wardrobe', shopper=saved['shopper_id'])
        self.assertEqual([(r['worn_size'], r['report']) for r in wardrobe['fit_reports']], [(30, 'right')])

    def test_worn_size_must_be_a_whole_chart_size(self):
        rec_id = self.get_recommendation()['recommendation_id']
        for bad in (29.9, '29', True, 99, None):
            status, body = self.send_report(rec_id, worn=bad)
            self.assertEqual((status, body), (400, {'error': 'Worn size is outside the published chart range'}), bad)

    def test_report_value_must_be_known(self):
        rec_id = self.get_recommendation()['recommendation_id']
        self.assertEqual(self.send_report(rec_id, fit='massive')[0], 400)

    def test_recommendation_for_unknown_shopper_is_refused(self):
        status, _ = self.call('POST', '/api/recommend', {'owned_size': 28, 'feel': -2, 'intent': 'regular',
                                                         'query': RIGID}, 'A' * 22)
        self.assertEqual(status, 404)

    # Shop search (issue #19)
    def test_search_ranks_the_matching_style_first(self):
        status, body = self.call('POST', '/api/search', {'query': 'super high rise ankle jeans'})
        self.assertEqual(status, 200)
        self.assertTrue(body['matched'])
        self.assertEqual(body['results'][0]['id'], 'ribcage')
        self.assertEqual(len(body['results']), 5)

    def test_search_says_when_nothing_matches_well(self):
        status, body = self.call('POST', '/api/search', {'query': 'zzzz qqqq'})
        self.assertEqual((status, body['matched']), (200, False))

    def test_search_refuses_other_clothing_and_bad_input(self):
        self.assertEqual(self.call('POST', '/api/search', {'query': 'summer dress'})[0], 400)
        for bad in ({'query': ''}, {'query': 42}, {'query': 'x' * 201}, {}):
            self.assertEqual(self.call('POST', '/api/search', bad)[0], 400, bad)

    def test_search_refuses_unexpected_fields(self):
        status, body = self.call('POST', '/api/search', {'query': 'straight leg', 'height': 170})
        self.assertEqual((status, body), (400, {'error': 'Unexpected field: height'}))

    # Delete my data (issue #5)
    def test_delete_removes_everything_the_shopper_stored(self):
        _, saved = self.save_pair()
        shopper = saved['shopper_id']
        self.save_pair(shopper, size=30, feel=0)
        rec = self.get_recommendation(shopper)
        self.send_report(rec['recommendation_id'], shopper=shopper)
        status, body = self.call('DELETE', '/api/shopper', shopper=shopper)
        self.assertEqual((status, body), (200, {'deleted': {'shoppers': 1, 'owned_pairs': 2, 'fit_reports': 1,
                                                           'recommendations': 1}}))
        # Check the database itself, not only the API, so nothing is left behind under another table.
        with closing(sqlite3.connect(str(Handler.db_path))) as conn:
            for table, column in (('shoppers', 'id'), ('owned_pairs', 'shopper_id'),
                                  ('fit_reports', 'shopper_id'), ('recommendations', 'shopper_id')):
                count = conn.execute(f'SELECT COUNT(*) FROM {table} WHERE {column} = ?', (shopper,)).fetchone()[0]
                self.assertEqual(count, 0, table)
            self.assertIsNone(conn.execute('SELECT 1 FROM recommendations WHERE id = ?',
                                           (rec['recommendation_id'],)).fetchone())

    def test_after_deletion_the_id_no_longer_works(self):
        _, saved = self.save_pair()
        shopper = saved['shopper_id']
        rec = self.get_recommendation(shopper)
        self.call('DELETE', '/api/shopper', shopper=shopper)
        self.assertEqual(self.call('GET', '/api/wardrobe', shopper=shopper)[0], 404)
        self.assertEqual(self.save_pair(shopper)[0], 404)                       # cannot be brought back to life
        self.assertEqual(self.send_report(rec['recommendation_id'], shopper=shopper)[0], 404)
        self.assertEqual(self.call('DELETE', '/api/shopper', shopper=shopper)[0], 404)   # second delete

    def test_delete_leaves_other_shoppers_alone(self):
        _, alice = self.save_pair()
        _, bob = self.save_pair(size=30)
        self.call('DELETE', '/api/shopper', shopper=alice['shopper_id'])
        status, wardrobe = self.call('GET', '/api/wardrobe', shopper=bob['shopper_id'])
        self.assertEqual((status, [p['size'] for p in wardrobe['pairs']]), (200, [30]))

    def test_delete_needs_a_valid_shopper_id(self):
        self.assertEqual(self.call('DELETE', '/api/shopper'), (400, {'error': 'Missing shopper ID'}))
        self.assertEqual(self.call('DELETE', '/api/shopper', shopper="x' OR '1'='1"),
                         (400, {'error': 'Invalid shopper ID'}))
        self.assertEqual(self.call('DELETE', '/api/shopper', shopper='A' * 22),
                         (404, {'error': 'Unknown shopper ID'}))

    def test_delete_on_any_other_path_is_refused(self):
        _, saved = self.save_pair()
        for path in ('/api/wardrobe', '/index.html', '/api/shopper/'):
            self.assertEqual(self.call('DELETE', path, shopper=saved['shopper_id'])[0], 404, path)
        self.assertEqual(self.call('GET', '/api/wardrobe', shopper=saved['shopper_id'])[0], 200)

    # Retention (issue #5)
    def test_making_a_recommendation_purges_old_ones(self):
        old = self.get_recommendation()['recommendation_id']
        with closing(sqlite3.connect(str(Handler.db_path))) as conn, conn:     # second 'conn' commits
            conn.execute("UPDATE recommendations SET created_on = '2000-01-01' WHERE id = ?", (old,))
        self.get_recommendation()
        self.assertEqual(self.send_report(old), (404, {'error': 'Unknown recommendation'}))

    # Data minimisation (issue #5): no body or identity data can be sent, on any endpoint
    def test_body_data_is_refused_when_saving_a_pair(self):
        for field, value in (('height_cm', 170), ('weight_kg', 60), ('waist_cm', 74), ('email', 'a@b.com')):
            status, body = self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': 28, 'feel': 0, field: value})
            self.assertEqual((status, body), (400, {'error': 'Unexpected field: ' + field}), field)

    def test_body_data_is_refused_when_asking_for_a_size(self):
        status, body = self.call('POST', '/api/recommend', {'owned_size': 28, 'feel': 0, 'intent': 'regular',
                                                            'query': RIGID, 'date_of_birth': '1999-01-01',
                                                            'height_cm': 170})
        self.assertEqual((status, body), (400, {'error': 'Unexpected field: date_of_birth, height_cm'}))

    def test_refused_request_stores_nothing(self):
        _, saved = self.save_pair()
        self.call('POST', '/api/wardrobe', {'product_id': '501', 'size': 30, 'feel': 0, 'weight_kg': 60},
                  saved['shopper_id'])
        _, wardrobe = self.call('GET', '/api/wardrobe', shopper=saved['shopper_id'])
        self.assertEqual([p['size'] for p in wardrobe['pairs']], [28])

    def test_the_fields_the_front_end_sends_are_still_accepted(self):
        # Guard against the allowed lists being too strict: these are exactly what index.html sends.
        self.assertEqual(self.save_pair()[0], 200)
        self.get_recommendation()

    # Bad and hostile input
    def test_injection_in_shopper_header_is_refused(self):
        self.save_pair()
        status, body = self.call('GET', '/api/wardrobe', shopper="x' OR '1'='1")
        self.assertEqual((status, body), (400, {'error': 'Invalid shopper ID'}))

    def test_injection_in_product_is_refused(self):
        status, body = self.call('POST', '/api/wardrobe', {'product_id': "501'; DROP TABLE owned_pairs; --",
                                                            'size': 28, 'feel': 0})
        self.assertEqual((status, body), (400, {'error': 'Unknown product'}))

    def test_wrong_types_are_refused(self):
        for bad in ({'product_id': '501', 'size': '28 OR 1=1', 'feel': 0},
                    {'product_id': '501', 'size': 28, 'feel': 'tight'},
                    {'product_id': ['501'], 'size': 28, 'feel': 0},
                    {'product_id': '501', 'size': 28, 'feel': False}):     # False == 0 in Python
            self.assertEqual(self.call('POST', '/api/wardrobe', bad)[0], 400)

    def test_unknown_but_well_formed_shopper_gets_404(self):
        status, _ = self.call('GET', '/api/wardrobe', shopper='A' * 22)
        self.assertEqual(status, 404)

    def test_missing_shopper_header_is_refused(self):
        self.assertEqual(self.call('GET', '/api/wardrobe')[0], 400)

    def test_database_errors_are_not_shown_to_the_browser(self):
        # Make the database fail on purpose and check the reply hides the SQLite message.
        failure = sqlite3.OperationalError('no such table: owned_pairs')
        with mock.patch('storage.list_wardrobe', side_effect=failure):
            status, body = self.save_pair()
        self.assertEqual((status, body), (500, {'error': 'Storage error'}))


class PublicFilesOnly(unittest.TestCase):
    """Issue #17: the browser may fetch the front end and nothing else on disk."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        Handler.db_path = Path(cls.tmp.name) / 'test.db'
        Handler.log_message = lambda *a: None
        cls.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def status(self, path):
        # http.client sends the path exactly as written, so tricks with .. are not tidied up on the way.
        conn = http.client.HTTPConnection('127.0.0.1', self.port)
        try:
            conn.request('GET', path)
            response = conn.getresponse()
            response.read()
            return response.status
        finally:
            conn.close()

    def test_front_end_is_served(self):
        self.assertEqual(self.status('/'), 200)
        self.assertEqual(self.status('/index.html'), 200)

    def test_database_is_not_served(self):
        self.assertEqual(self.status('/data/fitting_room.db'), 404)

    def test_source_code_tests_and_model_are_not_served(self):
        for path in ('/server.py', '/storage.py', '/recommendation_engine.py', '/requirements.txt',
                     '/tests/test_server.py', '/model/sensor_learned.json', '/START_WINDOWS.bat'):
            self.assertEqual(self.status(path), 404, path)

    def test_climbing_out_of_the_web_root_is_refused(self):
        for path in ('/../server.py', '/../data/fitting_room.db', '/%2e%2e/server.py', '/static/../server.py',
                     '/..%2fserver.py'):
            self.assertEqual(self.status(path), 404, path)

    def test_every_style_has_its_images_and_the_fonts_are_served(self):
        # The page builds image paths from product IDs, so a missing file would only show as a broken picture.
        from recommendation_engine import CATALOG
        for item in CATALOG:
            for kind in ('flat', 'fabric'):
                self.assertEqual(self.status(f"/img/{item['id']}-{kind}.jpg"), 200, item['id'] + kind)
        for font in ('bodoni-moda-latin-400-normal', 'bodoni-moda-latin-400-italic', 'archivo-latin-400-normal',
                     'archivo-latin-500-normal'):
            self.assertEqual(self.status(f'/fonts/{font}.woff2'), 200, font)

    def test_no_folder_listings(self):
        self.assertEqual(self.status('/data/'), 404)
        self.assertEqual(self.status('/tests/'), 404)

if __name__ == '__main__':
    unittest.main()
