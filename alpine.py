#!/usr/bin/env python3
"""CLI and loopback HTTP service for Ian's Alpine Guide."""
import argparse
import json
import os
import re
import zipfile
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from curriculum import StaleCheck, check, path_for, recommended
from epub import read_book
from reader import render
from guide import tokens, DEMO, ask, database, ingest, pdf_pages, status

SITE = Path(__file__).resolve().parent / "site"
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/site.js": ("site.js", "text/javascript"), "/llms.txt": ("llms.txt", "text/plain"),
          "/openapi.json": ("openapi.json", "application/json")}


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, data, mime="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def local_request(self):
        port = self.server.server_port
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        if port == 80:
            hosts.update({"localhost", "127.0.0.1"})
        if self.headers.get("Host") not in hosts:
            self.respond(403, {"error": "Use the loopback address."})
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in {f"http://{h}" for h in hosts}:
            self.respond(403, {"error": "Cross-origin requests are disabled."})
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path == "/api/status":
            with database(self.server.db_path) as db, db:
                db.execute("BEGIN")
                self.respond(200, {"corpus": status(db), "model": self.server.model})
        elif path == "/api/lessons":
            with database(self.server.db_path) as db, db:
                db.execute("BEGIN")
                corpus = status(db)
                lessons = path_for(db, corpus)
                suggestion = recommended(lessons)
                self.respond(200, {"revision": corpus.get("revision"), "lessons": lessons,
                                   "recommended_lesson": suggestion["id"] if suggestion else None})
        elif match := re.fullmatch(r"/(read|figure)/([0-9a-f]{16})/([0-9]{1,9})", path):
            kind, revision, identifier = match.groups()
            with database(self.server.db_path) as db, db:
                db.execute("BEGIN")
                if status(db).get("revision") != revision:
                    self.respond(410, {"error": "Collection changed. Ask again for a current citation."})
                    return
                if kind == "read":
                    content = render(db, revision, int(identifier))
                    mime = "text/html"
                else:
                    row = db.execute("SELECT data FROM figures WHERE id=?", (int(identifier),)).fetchone()
                    content, mime = row[0] if row else None, "image/jpeg"
                if content is None:
                    self.respond(404, {"error": "Unknown source location"})
                else:
                    self.respond(200, content, mime)
        elif path in ASSETS:
            name, mime = ASSETS[path]
            self.respond(200, (SITE / name).read_bytes(), mime)
        else:
            self.respond(404, {"error": "Unknown path"})

    def do_POST(self):
        if not self.local_request():
            return
        if self.path not in ("/api/ask", "/api/check"):
            self.respond(404, {"error": "Unknown path"})
            return
        if self.headers.get_content_type() != "application/json":
            self.respond(415, {"error": "Send application/json"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                self.respond(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Expected 1–8192 bytes"})
                return
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object")
            with database(self.server.db_path) as db:
                result = (check(db, payload) if self.path == "/api/check" else
                          ask(db, payload.get("question"), self.server.model))
        except StaleCheck as e:
            self.respond(409, {"error": str(e)})
            return
        except ValueError as e:
            self.respond(400, {"error": str(e)})
            return
        self.respond(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=os.environ.get("ALPINE_DB", "data/guide.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Replace active index with two original practice pages")
    load = commands.add_parser("ingest", help="Replace active index with your 10th-edition EPUB or searchable PDF")
    load.add_argument("book", type=Path)
    commands.add_parser("status")
    query = commands.add_parser("ask")
    query.add_argument("question")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8741)
    args = parser.parse_args()
    model = os.environ.get("ALPINE_MODEL") or None
    if args.command == "serve":
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            server.db_path, server.model = args.db, model
            print(f"Ian’s Alpine Guide at http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        return
    with database(args.db) as db:
        if args.command == "demo":
            result = ingest(db, ((i, str(i), page) for i, page in enumerate(DEMO, 1)), demo=True)
        elif args.command == "ingest":
            if args.book.is_dir() or args.book.suffix.lower() == ".epub":
                read_book(db, args.book, tokens)
                result = status(db)
            else:
                result = ingest(db, pdf_pages(args.book))
        elif args.command == "ask":
            result = ask(db, args.question, model)
        else:
            result = status(db)
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ImportError, OSError, ValueError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
