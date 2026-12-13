import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from guide import database
from review.graphrag_compare import export_inputs, ranked_sources, source_lookup


class GraphComparisonTest(unittest.TestCase):
    def test_export_is_revision_scoped_and_never_overwrites_existing_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "study.sqlite"
            with database(path) as db, db:
                db.execute("INSERT INTO corpus VALUES ('Study book',10,'book','abcd',NULL,0)")
                db.execute("INSERT INTO publication VALUES ('epub','Study press','2026',1,1)")
                db.execute("INSERT INTO sections VALUES (1,'Navigation','Map notes','example#map','[]')")
                db.execute("INSERT INTO epub_fts VALUES ('map notes','map notes','Original fixture text.',1)")
            destination = Path(directory) / "input"
            self.assertEqual(export_inputs(path, destination), 1)
            text = (destination / "abcd-section-1.txt").read_text()
            self.assertEqual(text, "Navigation\n\nMap notes\n\nOriginal fixture text.")
            with self.assertRaisesRegex(ValueError, "new input"):
                export_inputs(path, destination)

    def test_official_table_mapping_verifies_corpus_and_ranked_source_content(self):
        locations = [("Navigation", "Maps"), ("Gear", "Packs")]
        expected = {"one.txt": (locations[0], "book passage"), "two.txt": (locations[1], "second text")}
        docs = [{"id": "a", "title": "one.txt", "text": "book\npassage"},
                {"id": "b", "title": "two.txt", "text": "second text"}]
        units = [{"document_id": "a", "text": "passage"}, {"document_id": "b", "text": "second text"}]
        by_text = source_lookup(expected, docs, units)
        self.assertEqual(ranked_sources(by_text, [{"text": "second text", "in_context": False},
            {"text": "passage"}, {"text": "passage"}, {"text": "second text"}]), locations)
        with self.assertRaisesRegex(ValueError, "missing"):
            source_lookup(expected, docs[:1], units)
        with self.assertRaisesRegex(ValueError, "uniquely"):
            ranked_sources(by_text, [{"text": "invented source"}])
        duplicated = source_lookup(expected, docs, [*units, {"document_id": "b", "text": "passage"}])
        with self.assertRaisesRegex(ValueError, "uniquely"):
            ranked_sources(duplicated, [{"text": "passage"}])
        with self.assertRaisesRegex(ValueError, "differ"):
            source_lookup(expected, [dict(docs[0], text="different edition")], units)
