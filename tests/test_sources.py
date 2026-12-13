import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from guide import database, ingest
from sources import PROVIDER_URLS, diagnostic, registry, traced_ask


class SourceTests(unittest.TestCase):
    def test_registry_tracks_active_collection_without_exposing_local_data(self):
        with TemporaryDirectory() as root, database(Path(root) / "guide.db") as db:
            empty = registry(db)
            self.assertNotIn("active-collection", {s["id"] for s in empty["sources"]})
            self.assertEqual(empty["review"]["qualified_instructor"], "pending")
            self.assertEqual(empty["conflicts"][0]["preferred_for_topic"], "wtc-textbooks")
            self.assertEqual(set(PROVIDER_URLS.values()), {
                s["url"] for s in empty["sources"] if s["storage"] == "curated_reference"
            })
            for demo in (True, False):
                corpus = ingest(db, [(1, "private page label", "confidential passage")], demo=demo)
                result = registry(db)
                book = next(s for s in result["sources"] if s["id"] == "active-collection")
                self.assertEqual(book["revision"], corpus["revision"])
                self.assertEqual(book["format"], "demo" if demo else "pdf")
                if not demo:
                    self.assertEqual(book["title"], "Imported PDF")
                    self.assertIsNone(book["edition"])
                    self.assertIn("unverified", book["metadata_basis"])
                self.assertEqual("redistribution" in book["rights"], not demo)
                serialized = json.dumps(result)
                for secret in ("confidential passage", "private page label", root):
                    self.assertNotIn(secret, serialized)

    def test_trace_uses_only_public_ids_and_native_numbers(self):
        revision = "1234567890abcdef"
        result = {"corpus": {"revision": revision}, "status": "answered", "route": "mixed",
                  "retrieval_attempts": 2, "claims": [{"text": "personal note"}],
                  "sources": [{"url": "/read/" + revision + "/90", "excerpt": "private passage"},
                              {"url": "/read/0000000000000000/91"}, {"url": PROVIDER_URLS["wtc"]},
                              {"url": "https://my.example/secret"}, {"pdf_page": 7},
                              {"pdf_page": "private page"}, {"pdf_page": True}]}
        trace = diagnostic(result, 4.125)
        self.assertEqual(trace["source_locations"], ["page-7", "section-90", "wtc"])
        self.assertEqual(trace["revision"], revision)
        self.assertEqual(trace["route"], "mixed")
        self.assertEqual(trace["claim_count"], 1)
        self.assertEqual(trace["retrieval_attempts"], 2)
        result.update(status="private status", route="private route", retrieval_attempts="private count",
                      corpus={"revision": "private edition"})
        self.assertNotIn("private", json.dumps(diagnostic(result, 2)))

    def test_trace_is_opt_in_and_stderr_only(self):
        @traced_ask
        def example(question):
            return {"corpus": {}, "status": "insufficient_evidence", "route": "textbook", "claims": [],
                    "sources": [], "retrieval_attempts": 0, "notice": question}

        for value in ("", "1"):
            with patch.dict(os.environ, ALPINE_TRACE=value), redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(example("learner diary")["notice"], "learner diary")
            self.assertEqual(out.getvalue(), "")
            if value == "1":
                self.assertEqual(json.loads(err.getvalue())["event"], "study_query")
                self.assertNotIn("learner diary", err.getvalue())
            else:
                self.assertEqual(err.getvalue(), "")
