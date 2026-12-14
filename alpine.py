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
from urllib.parse import parse_qs, urlsplit

from curriculum import StaleCheck, check, learning_path
from course_paths import course_overview
from docs_view import document_page
from epub import read_book
from learner import StaleProfile, get_profile, suggest_practice, update_profile
from live_sources import briefing, locations
from sources import registry
from teaching import configured_model
from reader import render
from guide import tokens, DEMO, ask, database, ingest, pdf_pages, status

SITE = Path(__file__).resolve().parent / "site"
ROOT = SITE.parent
PAGES = {"/": "index.html", "/companion": "companion.html", "/course-prep": "course-prep.html"}
DOCS = {"/setup": "setup.md", "/readme": "README.md", "/review": "review/course-preparation.md"}
# Only files intentionally packaged in site/ can be served. Book files and learner data
# live outside this tree and are available only through their specific reader/API routes.
MEDIA = {".html": "text/html", ".css": "text/css", ".js": "text/javascript",
         ".json": "application/json", ".txt": "text/plain", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".png": "image/png",
         ".mp4": "video/mp4", ".woff2": "font/woff2"}
ASSETS = {"/" + path.relative_to(SITE).as_posix(): (path, MEDIA[path.suffix])
          for path in SITE.rglob("*") if path.is_file() and not path.is_symlink() and path.suffix in MEDIA}


class StudyServer(ThreadingHTTPServer):
    # A cold browser opens parallel connections for scripts, media and the lesson API.
    request_queue_size = 32


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, data, mime="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime if mime == "application/octet-stream" or mime.startswith(("image/", "font/", "video/")) else mime + "; charset=utf-8")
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
        url = urlsplit(self.path)
        path = url.path
        params = parse_qs(url.query)
        if path in {"/api/status", "/api/lessons", "/api/course-paths", "/api/sources", "/api/learner", "/api/practice"}:
            try:
                with database(self.server.db_path) as db, db:
                    db.execute("BEGIN")
                    if path == "/api/status":
                        result = {"corpus": status(db), "model": self.server.model}
                    elif path == "/api/lessons":
                        result = learning_path(db, status(db))
                    elif path == "/api/course-paths":
                        result = course_overview(db, status(db), params.get("goal", [None])[0])
                    elif path == "/api/learner":
                        result = get_profile(db)
                    elif path == "/api/practice":
                        result = suggest_practice(db)
                    else:
                        result = registry(db)
                self.respond(200, result)
            except ValueError as error:
                self.respond(400, {"error": str(error)})
        elif path == "/api/areas":
            self.respond(200, {"areas": locations()})
        elif path == "/api/advisories":
            try:
                self.respond(200, briefing(params.get("area", [""])[0]))
            except ValueError as error:
                self.respond(400, {"error": str(error)})
        elif path == "/book.enc" and (ROOT / "gift/book.enc").is_file():
            self.respond(200, (ROOT / "gift/book.enc").read_bytes(), "application/octet-stream")
        elif path in DOCS:
            self.respond(200, document_page(ROOT / DOCS[path]), "text/html")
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
        elif path in PAGES or path in ASSETS:
            asset, mime = ASSETS["/" + PAGES[path] if path in PAGES else path]
            self.respond(200, asset.read_bytes(), mime)
        else:
            self.respond(404, {"error": "Unknown path"})

    def do_POST(self):
        if not self.local_request():
            return
        if self.path not in ("/api/ask", "/api/check", "/api/learner"):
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
                if self.path == "/api/check":
                    result = check(db, payload)
                elif self.path == "/api/learner":
                    result = update_profile(db, payload)
                else:
                    result = ask(db, payload.get("question"), self.server.model, payload.get("context"))
        except (StaleCheck, StaleProfile) as e:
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
    commands.add_parser("sources", help="Show source provenance and review status")
    commands.add_parser("areas", help="List supported official briefing areas")
    advisory = commands.add_parser("advisories", help="Look up official sources for an area")
    advisory.add_argument("area")
    commands.add_parser("practice", help="Suggest desk practice from confirmed gear and goals")
    course = commands.add_parser("course-paths", help="Explore the course pathway and its prerequisites")
    course.add_argument("--goal", choices=["wtc", "iag", "general"])
    query = commands.add_parser("ask")
    query.add_argument("question")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8741)
    args = parser.parse_args()
    model = configured_model() if args.command in ("serve", "ask") else None
    if args.command == "serve":
        with StudyServer(("127.0.0.1", args.port), Handler) as server:
            server.db_path, server.model = args.db, model
            print(f"Ian’s Alpine Guide at http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        return
    if args.command in ("areas", "advisories"):
        result = locations() if args.command == "areas" else briefing(args.area)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    with database(args.db) as db:
        if args.command == "sources":
            result = registry(db)
        elif args.command == "practice":
            result = suggest_practice(db)
        elif args.command == "course-paths":
            result = course_overview(db, status(db), args.goal)
        elif args.command == "demo":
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
