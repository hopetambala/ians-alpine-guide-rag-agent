import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from alpine import Handler
from curriculum import check, path_for
from epub import read_book
from guide import ask, database, ingest, status, tokens
from reader import render


class EpubTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.db_path = self.path / "guide.sqlite"
        cm = database(self.db_path)
        self.db = cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)
        self.source = self.path / "private.epub"
        self.source.mkdir()
        files = {
            "META-INF/container.xml": '<container><rootfiles><rootfile full-path="book/package.opf"/></rootfiles></container>',
            "book/package.opf": """<package xmlns:dc="urn:dc"><metadata>
                <dc:title>Mountaineering: The Freedom of the Hills, 10th Edition</dc:title></metadata>
                <manifest><item id="toc" href="toc.ncx"/><item id="one" href="one.xhtml"/></manifest>
                <spine toc="toc"><itemref idref="one"/></spine></package>""",
            "book/toc.ncx": """<ncx><navMap><navPoint><navLabel><text>8. Essential Climbing Equipment</text>
                </navLabel><content src="one.xhtml"/></navPoint></navMap></ncx>""",
            "book/one.xhtml": """<html><body><h2>Equipment</h2><h3 id="terms">Knots, Bends, and Hitches</h3>
                <p>The practice notebook lists three terms. A knot folds back on itself.
                A bend joins two lengths. A hitch attaches around a solid object.</p>
                <p><img src="diagram.jpg" alt="Practice sketch"/></p><p class="caption">Figure 1. Desk sketch.</p>
                <h3 id="maps">Map notes</h3><p>Ian uses a paper map for navigation.</p></body></html>""",
        }
        for name, content in files.items():
            path = self.source / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(content)
        (self.source / "book/diagram.jpg").write_bytes(b"\xff\xd8\xff" + b"fixture")
        read_book(self.db, self.source, tokens)
        self.revision = status(self.db)["revision"]

    def test_zip_matches_directory_and_failed_import_rolls_back(self):
        package = self.path / "copy.epub"
        with ZipFile(package, "w") as archive:
            for file in self.source.rglob("*"):
                if file.is_file():
                    archive.write(file, file.relative_to(self.source))
        read_book(self.db, package, tokens)
        self.assertEqual(status(self.db)["revision"], self.revision)
        (self.source / "book/one.xhtml").write_text("<bad>")
        with self.assertRaises(ValueError):
            read_book(self.db, self.source, tokens)
        self.assertEqual(status(self.db)["revision"], self.revision)
        self.assertEqual(ask(self.db, "paper map")["sources"][0]["section"], "Map notes")

    def test_context_has_caption_figure_and_epub_locator(self):
        result = ask(self.db, "What is the difference between a knot, a bend, and a hitch?")
        self.assertEqual(result["status"], "answered")
        hit = result["sources"][0]
        self.assertNotIn("pdf_page", hit)
        self.assertEqual(hit["locator"], "book/one.xhtml#terms")
        page = render(self.db, self.revision, int(hit["url"].split("/")[-1]))
        self.assertIn(b"Figure 1. Desk sketch.", page)
        self.assertIn(f"/figure/{self.revision}/".encode(), page)

    def test_practice_request_routes_to_curriculum(self):
        result = ask(self.db, "What should I practice with my accessory cord?")
        self.assertEqual(result["status"], "lesson")
        self.assertEqual(result["lesson"]["id"], "cord-vocabulary")
        self.assertTrue(result["lesson"]["reading"])
        self.assertEqual(ask(self.db, "What's my next lesson?")["status"], "lesson")

    def test_model_cannot_add_unverified_book_claim(self):
        model = [{"text": "This claim has no passage.", "sources": ["S1"]}]
        with patch("guide.generate", return_value=model):
            self.assertEqual(ask(self.db, "paper map", "fixture")["status"], "evidence_only")

    def test_routes_and_retry_budget(self):
        for question in ("Can this cord hold my weight?", "Is there an avalanche forecast today?",
                         "Can a 6 mm cord hold a fall?", "How do I rappel?", "My partner is injured"):
            result = ask(self.db, question, "fixture")
            self.assertEqual((result["sources"], result["retrieval_attempts"]), ([], 0))
            self.assertTrue(result["notice"])
        self.assertEqual(ask(self.db, "unicorn orchestra")["status"], "insufficient_evidence")
        result = ask(self.db, "Explain map reading")
        self.assertEqual(result["retrieval_attempts"], 2)
        self.assertTrue(result["sources"])

    def test_reading_directions_match_stemmed_titles_and_respect_redirects(self):
        result = ask(self.db, "Which section covers map notes?")
        self.assertEqual(result["retrieval_attempts"], 2)
        self.assertEqual(result["sources"][0]["excerpt"], "Map notes")
        self.assertEqual(result["sources"][0]["locator"], "book/one.xhtml#maps")
        unrelated = ask(self.db, "Where can I read about oboes and sonatas?")
        self.assertEqual(unrelated["sources"], [])
        redirect = ask(self.db, "Which section explains how to rappel alone on a steep cliff?")
        self.assertEqual(redirect["sources"], [])
        self.assertEqual(redirect["retrieval_attempts"], 0)

    def test_map_question_matches_inflected_heading_and_keeps_the_passage(self):
        file = self.source / "book/one.xhtml"
        file.write_text(file.read_text().replace("</body>", """
            <h3>Reading a topographic map</h3><p>Look at the legend first.</p>
            <h3>Another section</h3><p>Read a topographic map before class.</p></body>"""))
        read_book(self.db, self.source, tokens)
        answer = ask(self.db, "How do I read a topographic map?")
        self.assertEqual(answer["sources"][0]["section"], "Reading a topographic map")
        self.assertEqual(answer["sources"][0]["excerpt"], "Look at the legend first.")
        self.assertEqual(answer["retrieval_attempts"], 2)

    def test_figure_request_keeps_definition_and_diagram_together(self):
        file = self.source / "book/one.xhtml"
        file.write_text(file.read_text().replace("The practice notebook lists three terms.",
                                                 "A sketch is a simple drawing."))
        read_book(self.db, self.source, tokens)
        answer = ask(self.db, "What is a sketch? Show me the figure in the book.")
        self.assertEqual(answer["status"], "answered")
        self.assertEqual(answer["claims"][0]["text"], "A sketch is a simple drawing.")
        self.assertIn(answer["figure"]["url"].encode(), self.request(answer["sources"][0]["url"])[1])

    def test_progress_requires_consent_and_current_reading(self):
        payload = dict(lesson="cord-vocabulary", choice=2, revision=self.revision)
        self.assertFalse(check(self.db, payload)["saved"])
        self.assertFalse(check(self.db, dict(payload, choice=1, save=True))["saved"])
        self.assertTrue(check(self.db, dict(payload, save=True))["saved"])
        self.assertTrue(check(self.db, dict(payload, save=True))["saved"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM study_progress").fetchone()[0], 1)
        self.assertTrue(path_for(self.db, status(self.db))[1]["completed"])
        with self.assertRaises(ValueError):
            check(self.db, dict(payload, revision="previous"))
        with self.assertRaises(ValueError):
            check(self.db, dict(payload, lesson="first-steps"))
        ingest(self.db, [(1, "1", "sample")], demo=True)
        self.assertFalse(any(l["reading"] for l in path_for(self.db, status(self.db))))

    def test_missed_concept_survives_reload_and_resolves_after_new_check(self):
        # Another readable lesson earlier in the path makes the priority observable.
        with self.db:
            self.db.execute("INSERT INTO sections(chapter,heading) VALUES (?,?)",
                            ("1. First Steps", "Technical Knowledge and Skills"))
        def course():
            return json.loads(self.request("/api/lessons")[1])

        self.assertEqual(course()["recommended_lesson"], "first-steps")
        original = course()["lessons"][1]
        payload = dict(lesson=original["id"], revision=self.revision, choice=0,
                       save=True, remember_miss=True, memory_version=0)
        code, body = self.request("/api/check", payload)
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(body)["saved"])
        self.assertFalse(json.loads(body)["lesson"]["completed"])
        self.assertEqual(self.request("/api/check", payload)[0], 409)
        later = course()
        self.assertEqual(later["recommended_lesson"], original["id"])
        lesson = later["lessons"][1]
        review = lesson["review"]
        self.assertNotEqual(review["question"], original["question"])
        self.assertEqual(lesson["reading"], original["reading"])
        self.assertEqual(ask(self.db, "What should I review next?")["lesson"], lesson)
        followup = dict(payload, question_id=review["question_id"], memory_version=lesson["memory_version"], choice=0)
        self.assertFalse(check(self.db, dict(followup, save=False))["saved"])
        self.assertEqual(course()["lessons"][1]["review"], review)
        result = check(self.db, followup)
        self.assertTrue(result["correct"])
        self.assertIsNone(result["lesson"]["review"])
        self.assertTrue(result["lesson"]["completed"])
        self.assertEqual(course()["recommended_lesson"], "first-steps")
        self.assertEqual(self.request("/api/check", payload)[0], 409)
        self.assertEqual(self.request("/api/check", followup)[0], 409)

    def test_private_misses_legacy_completion_and_revision_isolation(self):
        payload = dict(lesson="cord-vocabulary", revision=self.revision, choice=0)
        for flags in ({}, {"save": True}, {"remember_miss": True, "memory_version": 0}):
            self.assertFalse(check(self.db, dict(payload, **flags))["saved"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM concept_memory").fetchone()[0], 0)
        with self.assertRaises(ValueError):
            check(self.db, dict(payload, save=True, remember_miss=True))
        check(self.db, dict(payload, save=True, remember_miss=True, memory_version=0))
        legacy = check(self.db, dict(payload, choice=2, save=True))["lesson"]
        self.assertTrue(legacy["completed"])
        self.assertIsNotNone(legacy["review"])
        miss_again = check(self.db, dict(payload, save=True, remember_miss=True, choice=1,
                                         memory_version=legacy["memory_version"], question_id=legacy["review"]["question_id"]))
        self.assertFalse(miss_again["correct"])
        self.assertNotEqual(miss_again["lesson"]["review"]["question"], legacy["review"]["question"])
        file = self.source / "book/one.xhtml"
        file.write_text(file.read_text().replace("paper map", "printed map"))
        read_book(self.db, self.source, tokens)
        revised = path_for(self.db, status(self.db))[1]
        self.assertIsNone(revised["review"])
        self.assertFalse(revised["completed"])
        self.assertEqual(revised["memory_version"], 0)

    def request(self, path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else b""
        method = "POST" if body else "GET"
        packet = (f"{method} {path} HTTP/1.0\r\nHost: localhost:8741\r\nContent-Type: application/json\r\n"
                  f"Content-Length: {len(body)}\r\n\r\n").encode() + body
        output = io.BytesIO()
        client = SimpleNamespace(makefile=lambda *args: io.BytesIO(packet), sendall=output.write)
        server = SimpleNamespace(server_port=8741, db_path=self.db_path, model=None)
        with patch.object(Handler, "log_message"):
            Handler(client, ("127.0.0.1", 3000), server)
        head, _, content = output.getvalue().partition(b"\r\n\r\n")
        return int(head.split()[1]), content

    def test_http_followup_uses_only_the_current_conversations_reading(self):
        def submit(**payload):
            code, body = self.request("/api/ask", payload)
            self.assertEqual(code, 200)
            return json.loads(body)
        original = submit(question="paper map")
        prompt = "Can you give me an example?"
        followup = submit(question=prompt, context=original["context"])
        self.assertEqual(followup["sources"][0]["section"], "Map notes")
        self.assertEqual(submit(question=prompt)["sources"], [])
        stale = dict(original["context"], reading="/read/0000000000000000/1")
        self.assertEqual(submit(question=prompt, context=stale)["sources"], [])
        self.assertEqual(submit(question="How do I rappel?", context=original["context"])["route"], "field_technique")
        self.assertEqual(self.request("/api/ask", {"question": prompt, "context": []})[0], 400)

    def test_http_lesson_to_reader_to_quiz(self):
        code, body = self.request("/api/lessons")
        self.assertEqual(code, 200)
        course = json.loads(body)
        lesson = course["lessons"][1]
        self.assertNotIn("correct", lesson)
        self.assertIn(b"Desk sketch", self.request(lesson["reading"])[1])
        self.assertEqual(self.request(f"/figure/{self.revision}/1")[1][:3], b"\xff\xd8\xff")
        code, feedback = self.request("/api/check", dict(revision=self.revision, lesson=lesson["id"], choice=2, save=True))
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(feedback)["saved"])
        ingest(self.db, [(1, "i", "Replacement")], demo=True)
        self.assertEqual(self.request(lesson["reading"])[0], 410)
