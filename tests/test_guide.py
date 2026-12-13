import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from alpine import Handler
from guide import DEMO, ask, database, ingest, pdf_pages, status


class GuideTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite"
        self.db = self.enter_database()

    def enter_database(self):
        db = database(self.path)
        result = db.__enter__()
        self.addCleanup(db.__exit__, None, None, None)
        return result

    def demo(self):
        return ingest(self.db, ((i, str(i), p) for i, p in enumerate(DEMO, 1)), demo=True)

    def test_retrieval_and_empty(self):
        self.assertEqual(ask(self.db, "knots")["status"], "empty")
        self.demo()
        result = ask(self.db, "resealable pouch")
        self.assertEqual(result["corpus"]["kind"], "demo")
        self.assertEqual(result["sources"][0]["pdf_page"], 2)
        self.assertEqual(result["status"], "evidence_only")
        self.assertEqual(ask(self.db, "volcano")["status"], "insufficient_evidence")

    def test_replace_and_rollback(self):
        self.demo()
        with self.assertRaises(ValueError):
            ingest(self.db, [(1, "i", "")])
        self.assertEqual(status(self.db)["kind"], "demo")
        ingest(self.db, [(1, "i", ""), (2, "1", "A sample unique phrase")])
        self.assertEqual(status(self.db)["skipped"], 1)
        self.assertEqual(ask(self.db, "pouch")["sources"], [])
        hit = ask(self.db, "unique phrase")["sources"][0]
        self.assertEqual((hit["pdf_page"], hit["page_label"]), (2, "1"))

    def test_real_pdf_roundtrip(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        writer = PdfWriter()
        writer.add_blank_page(200, 200)
        page = writer.add_blank_page(200, 200)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):
            DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 20 100 Td (A pocket notebook) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        path = self.path.with_suffix(".pdf")
        writer.write(path)
        imported = ingest(self.db, pdf_pages(path))
        self.assertEqual(imported["skipped"], 1)
        self.assertEqual((imported["title"], imported["edition"], imported["format"]), ("Imported PDF", None, "pdf"))
        self.assertEqual(ask(self.db, "notebook")["sources"][0]["pdf_page"], 2)

    def test_old_pdf_index_loses_assumed_identity_but_keeps_citations(self):
        from sources import registry
        original = ingest(self.db, [(1, "iv", "A desk notebook for observations.")])
        with self.db:
            self.db.execute("UPDATE corpus SET title='Mountaineering: The Freedom of the Hills', edition=10")
        with database(self.path) as reopened:
            corpus = status(reopened)
            self.assertEqual(corpus, original)
            self.assertEqual(tuple(reopened.execute("SELECT title, edition FROM corpus").fetchone()), ("Imported PDF", None))
            result = ask(reopened, "desk notebook")
            self.assertEqual(result["corpus"], corpus)
            self.assertEqual((result["sources"][0]["pdf_page"], result["sources"][0]["page_label"]), (1, "iv"))
            source = next(s for s in registry(reopened)["sources"] if s["id"] == "active-collection")
            self.assertEqual((source["title"], source["edition"], source["format"]), ("Imported PDF", None, "pdf"))
            self.assertEqual(source["revision"], original["revision"])

    def test_model_response_and_citation_validation(self):
        self.demo()
        for cited, expected in [("S1", "answered"), ("S99", "evidence_only")]:
            def send(req, timeout):
                self.assertEqual(req.full_url, "http://127.0.0.1:11434/api/chat")
                payload = json.loads(req.data)
                self.assertIn("resealable pouch", payload["messages"][1]["content"])
                generated = {"claims": [{"text": "Ian used a pouch.", "sources": [cited]}]}
                return io.BytesIO(json.dumps({"message": {"content": json.dumps(generated)}}).encode())
            with patch("urllib.request.urlopen", side_effect=send):
                result = ask(self.db, "resealable pouch", "fixture")
            self.assertEqual(result["status"], expected)
        with patch("urllib.request.urlopen", side_effect=OSError()):
            self.assertIn("notice", ask(self.db, "pouch", "fixture"))

    def test_http_contract(self):
        self.demo()
        from types import SimpleNamespace
        server = SimpleNamespace(server_port=8741, db_path=self.path, model=None)
        def request(method, path, body=b"", host="localhost:8741"):
            # Drive the real HTTP parser/handler via in-memory streams for portable CI.
            packet = (f"{method} {path} HTTP/1.0\r\nHost: {host}\r\nContent-Type: application/json\r\n"
                      f"Content-Length: {len(body)}\r\n\r\n").encode() + body
            output = io.BytesIO()
            class Client:
                def makefile(self, *args): return io.BytesIO(packet)
                def sendall(self, data): output.write(data)
            with patch.object(Handler, "log_message"):
                Handler(Client(), ("127.0.0.1", 2000), server)
            head, _, data = output.getvalue().partition(b"\r\n\r\n")
            return int(head.split()[1]), data
        for path in ["/", "/api/status", "/llms.txt", "/openapi.json", "/site.js", "/style.css",
                     "/companion", "/course-prep", "/setup", "/readme", "/review",
                     "/api/course-paths?goal=iag", "/api/learner", "/api/practice", "/api/areas", "/api/sources"]:
            self.assertEqual(request("GET", path)[0], 200)
        code, data = request("POST", "/api/ask", b'{"question":"pouch"}')
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["sources"][0]["pdf_page"], 2)
        self.assertEqual(request("POST", "/api/ask", b"{}")[0], 400)
        self.assertEqual(request("GET", "/api/status", host="example.org")[0], 403)

        self.assertEqual(request("GET", "/api/course-paths?goal=unknown")[0], 400)
        self.assertEqual(request("GET", "/api/advisories")[0], 400)
        self.assertEqual(request("GET", "/api/advisories?area=unknown")[0], 400)
        with patch("alpine.briefing", return_value={"sources": []}) as fetch:
            self.assertEqual(request("GET", "/api/advisories?area=mosquito-flat")[0], 200)
            fetch.assert_called_once_with("mosquito-flat")
        edit = dict(version=0, goal="wtc", action="set_goal", consent=False)
        self.assertEqual(request("POST", "/api/learner", json.dumps(edit).encode())[0], 400)
        edit["consent"] = True
        code, body = request("POST", "/api/learner", json.dumps(edit).encode())
        self.assertEqual((code, json.loads(body)["version"]), (200, 1))
        self.assertEqual(request("POST", "/api/learner", json.dumps(edit).encode())[0], 409)
        self.assertEqual(json.loads(request("GET", "/api/course-paths")[1])["goal"], "wtc")
