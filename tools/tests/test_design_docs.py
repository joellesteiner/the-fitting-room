"""Checks that the design documents in docs/design still describe the code (issue #7).

Documents drift silently: a new route or table is added and the diagrams stay as they were.
These tests read the code and the documents and fail the build when they disagree.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / 'docs' / 'design'


def read(path):
    return path.read_text(encoding='utf-8')


class DesignDocsMatchTheCode(unittest.TestCase):
    def test_every_api_route_is_in_the_route_table(self):
        # Every '/api/...' address written in server.py must appear in architecture.md.
        routes = set(re.findall(r"'(/api/[a-z]+)'", read(ROOT / 'app' / 'server.py')))
        self.assertIn('/api/recommend', routes)
        doc = read(DESIGN / 'architecture.md')
        missing = sorted(r for r in routes if f'`{r}`' not in doc)
        self.assertEqual(missing, [], 'Routes missing from the route table in architecture.md')

    def test_every_table_is_in_the_data_model(self):
        # The bracket after the name skips prose such as "CREATE TABLE IF NOT EXISTS skips a table".
        tables = set(re.findall(r'CREATE TABLE IF NOT EXISTS (\w+) \(', read(ROOT / 'app' / 'storage.py')))
        self.assertIn('fit_reports', tables)
        model = read(DESIGN / 'diagrams' / 'data_model_v2.mmd')
        missing = sorted(t for t in tables if not re.search(rf'^\s*{t} \{{', model, re.MULTILINE))
        self.assertEqual(missing, [], 'Tables missing from data_model_v2.mmd')

    def test_architecture_md_shows_every_diagram_exactly_as_its_source(self):
        # The Mermaid blocks in architecture.md are copies of the .mmd files, so GitHub draws
        # the same diagrams that are rendered into images for the report.
        doc = read(DESIGN / 'architecture.md')
        sources = sorted((DESIGN / 'diagrams').glob('*.mmd'))
        self.assertGreaterEqual(len(sources), 6)
        for source in sources:
            with self.subTest(diagram=source.name):
                block = '```mermaid\n' + read(source).rstrip('\n') + '\n```'
                self.assertIn(block, doc)

    def test_change_log_cites_every_adr(self):
        log = read(DESIGN / 'change_log.md')
        for adr in sorted((ROOT / 'docs' / 'adr').glob('[0-9][0-9][0-9][0-9]-*.md')):
            with self.subTest(adr=adr.name):
                self.assertIn(adr.name, log)

    def test_no_en_or_em_dashes_in_the_design_docs(self):
        for path in sorted(DESIGN.rglob('*')):
            if path.suffix in ('.md', '.mmd'):
                with self.subTest(file=path.name):
                    text = read(path)
                    self.assertNotIn('–', text)
                    self.assertNotIn('—', text)


if __name__ == '__main__':
    unittest.main()
