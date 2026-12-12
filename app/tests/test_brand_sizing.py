"""Tests for cross brand sizing (issue #22): the chart data, the translation and the API."""
import csv
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import brand_sizing
from brand_sizing import CHARTS, CHARTS_FILE, NONE_FITS, translate
from recommendation_engine import HIP, WAIST
from server import Handler

LEVIS = "Levi's"


class ChartData(unittest.TestCase):
    def test_every_row_says_where_it_came_from(self):
        with open(CHARTS_FILE, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertGreater(len(rows), 40)
        for row in rows:
            self.assertTrue(row['source_url'].startswith('https://'), row)
            self.assertRegex(row['accessed'], r'^\d{4}-\d\d-\d\d$')

    def test_only_brands_with_their_own_chart_are_included(self):
        # Zara, H&M and Primark could only be read from third party or unverified pages, so they stay out.
        self.assertEqual(set(CHARTS), {LEVIS, 'ASOS Design Petite', 'ASOS Design Tall', 'ASOS Design Curve',
                                       'Next', 'Mango'})

    def test_measurements_grow_with_size(self):
        # A typing mistake in the chart would very likely break this order.
        for brand, chart in CHARTS.items():
            waists = [s['waist'] for s in chart['sizes']]
            hips = [s['hip'] for s in chart['sizes']]
            self.assertEqual(waists, sorted(waists), brand)
            self.assertEqual(hips, sorted(hips), brand)

    def test_levis_rows_match_the_chart_the_engine_already_uses(self):
        # Two independent readings of the Levi's chart (001 and 30 Nov) must agree.
        for row in CHARTS[LEVIS]['sizes']:
            size = int(row['size'][1:])
            self.assertEqual((row['waist'], row['hip']), (WAIST[size], HIP[size]))


class Translate(unittest.TestCase):
    def test_worked_example_levis_w28_to_mango(self):
        r = translate(LEVIS, 'W28', 0, 'Mango')
        self.assertEqual((r['decision'], r['size']), ('recommend', 'UK 10 (M)'))
        self.assertEqual(r['match']['chart_waist_cm'], 72)
        self.assertGreaterEqual(r['confidence'], 0.5)

    def test_belief_adds_up_to_one(self):
        for feel in (-2, 0, 2):
            r = translate(LEVIS, 'W30', feel, 'Next')
            self.assertAlmostEqual(sum(r['belief'].values()), 1.0, places=3)

    def test_tight_never_moves_down_and_loose_never_moves_up(self):
        order = {brand: [s['size'] for s in chart['sizes']] for brand, chart in CHARTS.items()}
        for to_brand in ('Next', 'Mango', 'ASOS Design Tall'):
            for row in CHARTS[LEVIS]['sizes']:
                base = order[to_brand].index(translate(LEVIS, row['size'], 0, to_brand)['size'])
                tight = order[to_brand].index(translate(LEVIS, row['size'], -2, to_brand)['size'])
                loose = order[to_brand].index(translate(LEVIS, row['size'], 2, to_brand)['size'])
                self.assertGreaterEqual(tight, base, (row['size'], to_brand))
                self.assertLessEqual(loose, base, (row['size'], to_brand))

    def test_how_the_pair_fits_can_settle_an_unsure_answer(self):
        # Levi's W27 (72 cm) sits between Mango S (66) and M (72) when it fits just right.
        answers = {feel: translate(LEVIS, 'W27', feel, 'Mango') for feel in (-2, 0, 2)}
        self.assertEqual(answers[0]['decision'], 'abstain')
        self.assertEqual((answers[-2]['decision'], answers[-2]['size']), ('recommend', 'UK 10 (M)'))
        self.assertEqual((answers[2]['decision'], answers[2]['size']), ('recommend', 'UK 8 (S)'))

    def test_same_brand_gives_back_the_same_size(self):
        for brand in ('Next', 'Mango', LEVIS):
            for row in CHARTS[brand]['sizes'][1:-1]:
                self.assertEqual(translate(brand, row['size'], 0, brand)['size'], row['size'])

    def test_outside_the_chart_abstains_and_says_so(self):
        r = translate(LEVIS, 'W24', 0, 'ASOS Design Curve')     # Curve starts at UK 18
        self.assertEqual(r['decision'], 'abstain')
        self.assertTrue(r['outside_chart'])
        self.assertGreater(r['belief'][NONE_FITS], r['confidence'])
        self.assertIn('outside', r['abstain_reasons'][0])

    def test_between_two_sizes_abstains(self):
        r = translate(LEVIS, 'W27', 0, 'Mango')                 # 72 cm sits between Mango S (66) and M (72)
        self.assertEqual(r['decision'], 'abstain')
        self.assertFalse(r['outside_chart'])
        self.assertIn('between two', r['abstain_reasons'][0])

    def test_unsure_message_never_shows_the_bar_itself(self):
        # Found in review of #23: 49.88% was printed as "only 50%, below our 50% bar".
        r = translate(LEVIS, 'W26', -2, 'ASOS Design Petite')
        self.assertEqual(r['decision'], 'abstain')
        self.assertAlmostEqual(r['confidence'], 0.4988, places=4)
        self.assertIn('only 49%', r['abstain_reasons'][0])
        for brand in CHARTS:
            for row in CHARTS[brand]['sizes']:
                for feel in (-2, 0, 2):
                    for to_brand in CHARTS:
                        reasons = ' '.join(translate(brand, row['size'], feel, to_brand)['abstain_reasons'])
                        self.assertNotIn('only 50%', reasons, (brand, row['size'], feel, to_brand))
        for feel in (-2, 0, 2):
            cells = [c.strip() for line in brand_sizing.example_table(feel=feel).splitlines()[2:]
                     for c in line.split('|')]
            for cell in cells:
                if cell.startswith('not sure'):
                    self.assertFalse(cell.endswith('50%)'), cell)

    def test_general_charts_carry_a_warning(self):
        warnings = ' '.join(translate(LEVIS, 'W28', 0, 'Mango')['warnings'])
        self.assertIn('Mango publishes a general chart', warnings)
        self.assertNotIn("Levi's publishes", warnings)

    def test_bad_input_is_refused(self):
        for args in [('Zara', 'M', 0, 'Next'), (LEVIS, 'W99', 0, 'Next'), (LEVIS, 'W28', 1, 'Next'),
                     (LEVIS, 'W28', True, 'Next'), (LEVIS, 28, 0, 'Next'), (LEVIS, 'W28', 0, 'Primark'),
                     (None, 'W28', 0, 'Next')]:
            with self.assertRaises(ValueError, msg=args):
                translate(*args)

    def test_example_table_covers_every_size(self):
        table = brand_sizing.example_table()
        self.assertEqual(len(table.splitlines()), 2 + len(CHARTS[LEVIS]['sizes']))


class Api(unittest.TestCase):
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

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_brands_lists_every_brand_with_its_source(self):
        status, body = self.call('GET', '/api/brands')
        self.assertEqual(status, 200)
        brands = {b['brand']: b for b in body['brands']}
        self.assertEqual(set(brands), set(CHARTS))
        self.assertIn('W28', brands[LEVIS]['sizes'])
        self.assertTrue(all(b['source'].startswith('https://') for b in body['brands']))

    def test_translate_answers(self):
        status, body = self.call('POST', '/api/translate', {'from_brand': LEVIS, 'from_size': 'W28', 'feel': 0,
                                                            'to_brand': 'Mango'})
        self.assertEqual((status, body['decision'], body['size']), (200, 'recommend', 'UK 10 (M)'))

    def test_translate_refuses_body_data(self):
        status, body = self.call('POST', '/api/translate', {'from_brand': LEVIS, 'from_size': 'W28', 'feel': 0,
                                                            'to_brand': 'Mango', 'waist_cm': 74})
        self.assertEqual((status, body), (400, {'error': 'Unexpected field: waist_cm'}))

    def test_translate_refuses_unknown_brand(self):
        status, body = self.call('POST', '/api/translate', {'from_brand': 'Zara', 'from_size': 'M', 'feel': 0,
                                                            'to_brand': 'Mango'})
        self.assertEqual((status, body), (400, {'error': 'Unknown brand'}))

    def test_translate_stores_nothing(self):
        # No endpoint in this class touches storage, so the database file must not even be created.
        self.call('POST', '/api/translate', {'from_brand': LEVIS, 'from_size': 'W28', 'feel': 0, 'to_brand': 'Next'})
        self.assertFalse(Path(Handler.db_path).exists())

if __name__ == '__main__':
    unittest.main()
