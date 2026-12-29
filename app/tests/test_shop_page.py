"""Checks that the shop page and the server agree about cross brand sizing (issue #36).

The page is read as text, so these run without a browser. The journey itself (keyboard, phone
width, axe) was run in a real browser; see evidence/poc/20261229_cross_brand_shop_page.md.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brand_sizing  # noqa: E402
import observability  # noqa: E402
import server  # noqa: E402

PAGE = (server.PUBLIC / 'index.html').read_text(encoding='utf-8')


def between(start, end):
    """The part of the page from start up to the next end, so each check looks in one place only."""
    return PAGE.split(start, 1)[1].split(end, 1)[0]


class CrossBrandPanel(unittest.TestCase):
    def test_the_page_sends_exactly_the_fields_the_server_allows(self):
        call = between("api('/api/translate', {", '})')
        self.assertEqual(set(re.findall(r'(\w+):', call)), server.TRANSLATE_FIELDS)

    def test_the_fit_choices_are_the_ones_the_server_accepts(self):
        form = between('<form id="brandScreen"', '</form>')
        choices = {int(v) for v in re.findall(r'name="brandFeel" value="(-?\d+)"', form)}
        self.assertEqual(choices, set(brand_sizing.FEEL_LABEL))

    def test_the_form_asks_only_for_brands_a_size_and_a_fit(self):
        # No free text or number box, so there is nowhere to type a height, a weight or a name.
        form = between('<form id="brandScreen"', '</form>')
        self.assertEqual(set(re.findall(r'<input type="(\w+)"', form)), {'radio'})
        self.assertNotIn('<textarea', form)
        self.assertEqual(re.findall(r'<select id="(\w+)"', form), ['fromBrand', 'fromSize', 'toBrand'])

    def test_the_page_leaves_out_the_same_option_the_server_adds(self):
        # The page hides the "none of these sizes" option by its text, so the two must match.
        self.assertIn(f"size !== '{brand_sizing.NONE_FITS}'", PAGE)

    def test_every_address_the_page_calls_is_a_known_route(self):
        called = set(re.findall(r"(?:api|fetch)\('(/api/\w+)'", PAGE))
        self.assertIn('/api/brands', called)
        self.assertEqual(called - observability.KNOWN_ROUTES, set())


if __name__ == '__main__':
    unittest.main()
