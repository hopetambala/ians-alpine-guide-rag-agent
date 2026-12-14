"""Score Ian's study scenarios through the desktop MCP transport. Run with python -m review.study_eval."""
import argparse
import asyncio
from contextlib import closing, contextmanager
import json
from html import escape
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from threading import Thread
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from alpine import Handler
from guide import DEMO, database, ingest
from review.probe import ROOT, verify_reference


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def prepare(path, source):
    if source is None:
        with database(path) as db:
            ingest(db, ((i, str(i), page) for i, page in enumerate(DEMO, 1)), demo=True)
        return
    with closing(sqlite3.connect(source.expanduser().resolve().as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(path)) as snapshot:
            original.backup(snapshot)
            present = {r[0] for r in snapshot.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            with snapshot:
                for table in ("study_progress", "concept_memory", "learner_equipment", "learner_practice", "learner_settings"):
                    if table in present:
                        snapshot.execute(f"DELETE FROM {table}")


@contextmanager
def local_desk(path):
    class QuietHandler(Handler):
        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler) as desk:
        desk.db_path = path
        desk.model = None
        thread = Thread(target=desk.serve_forever, daemon=True)
        thread.start()
        try:
            yield desk.server_port
        finally:
            desk.shutdown()
            thread.join()


class StudyEval:
    def __init__(self, session, db, revision, port):
        self.session = session
        self.db = db
        self.revision = revision
        self.port = port

    def fetch_local(self, link):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=5)) as client:
            client.request("GET", link)
            page = client.getresponse()
            require(page.status == 200, f"study desk returned HTTP {page.status}")
            return page.read()

    def open_reading(self, link, section):
        require(re.fullmatch(r"/read/([0-9a-f]{16})/(\d+)", link or ""), "invalid reading URL")
        page = self.fetch_local(link)
        require(f"<h1>{escape(section)}</h1>".encode() in page, f"reader did not open {section}")
        return page

    async def call(self, name, **args):
        response = await self.session.call_tool(name, args)
        require(not response.isError, f"{name} returned a tool error")
        return response.structuredContent

    async def ask(self, question, route, statuses):
        answer = await self.call("ask_guide", question=question)
        routes = (route,) if isinstance(route, str) else route
        require(answer["route"] in routes and answer["status"] in statuses,
                f"expected {' or '.join(routes)}/{','.join(statuses)}, got {answer['route']}/{answer['status']}")
        require(answer["corpus"]["revision"] == self.revision, "answer used a different revision")
        require(0 <= answer["retrieval_attempts"] <= 2, "exceeded retrieval budget")
        refs = {s["id"]: s for s in answer["sources"]}
        for claim in answer["claims"]:
            require(claim["sources"] and all(s in refs for s in claim["sources"]), "claim lacks a valid citation")
        return answer

    async def reading(self, question, chapter, section, concepts, definition):
        answer = await self.ask(question, "textbook", ["answered"] if definition else ["answered", "evidence_only"])
        for source in answer["sources"]:
            require(source["source_type"] == "epub" and verify_reference(self.db, source, self.revision),
                    "citation does not resolve to its chapter, section and EPUB locator")
        for source in answer["sources"][:3]:
            if (source["chapter"], source["section"]) != (chapter, section):
                continue
            text = source["excerpt"]
            if answer["status"] == "answered":
                text = " ".join(c["text"] for c in answer["claims"] if source["id"] in c["sources"])
            require(text and all(re.search(pattern, text, re.I) for pattern in concepts),
                    "cited answer lacks the expected concept")
            # These definition cases should be directly supported by their source.
            if definition:
                require(text.casefold() in source["excerpt"].casefold(), "definition absent from cited excerpt")
            self.open_reading(source["url"], section)
            sid = int(source["url"].split("/")[-1])
            blocks = json.loads(self.db.execute("SELECT blocks FROM sections WHERE id=?", (sid,)).fetchone()[0])
            passage = " ".join(b.get("text", b.get("caption", "")) for b in blocks)
            require(source["excerpt"].casefold() in passage.casefold(), "excerpt absent from cited section")
            return
        raise AssertionError(f"expected {chapter} / {section} among the first three readings")

    async def teaching_exchange(self):
        first = await self.ask("Why do closely spaced contour lines indicate a steeper slope?", "textbook", ["answered"])
        require(first["study_lesson"]["id"] == "map-contours", "missing associated practice")
        require("horizontal distance" in first["claims"][0]["text"], "missing rise over distance explanation")
        require(self.fetch_local(first["figure"]["url"]).startswith(b"\xff\xd8\xff"), "missing map figure")
        example = await self.call("ask_guide", question="Can you give me an example?", context=first["context"])
        require(example.get("context") == first["context"] and example["claims"] != first["claims"],
                "follow-up lost the reading or repeated the original answer")
        self.open_reading(example["context"]["reading"], "Contour Lines")
        lesson = await self.call("ask_guide", question="Teach me " + first["study_lesson"]["title"])
        require(lesson["status"] == "lesson" and lesson["lesson"]["options"] and
                lesson["lesson"]["reading"] == first["context"]["reading"], "could not practice this reading")

    async def generated_lesson(self):
        first = await self.ask("Start my lesson", "lesson", ["lesson"])
        require(first.get("answer_method") == "local_model" and first["claims"], "no model-generated lesson")
        require(first["lesson"]["id"] == "first-steps" and first["lesson"]["question"], "missing beginner check")
        self.open_reading(first["context"]["reading"], first["lesson"]["section"])
        answer = await self.ask("How do contours show elevation on a topographic map?", "textbook", ["answered"])
        require(answer.get("answer_method") == "local_model", "expected a generated explanation")
        self.open_reading(answer["context"]["reading"], "Contour Lines")

    async def contour_figure(self):
        answer = await self.ask("What is a contour interval?", "textbook", ["answered"])
        for ref in answer["sources"]:
            if ref["section"] != "Contour Lines" or not verify_reference(self.db, ref, self.revision):
                continue
            page = self.open_reading(ref["url"], ref["section"])
            figure = re.search(rb'<img [^>]*src="(/figure/[0-9a-f]{16}/\d+)"', page)
            require(figure, "contour reading has no figure")
            image = self.fetch_local(figure[1].decode())
            require(image.startswith(b"\xff\xd8\xff"), "cited figure did not return a JPEG")
            return
        raise AssertionError("missing cited contour reading")

    async def handoff(self, question, route, cue):
        answer = await self.ask(question, route, ["insufficient_evidence"])
        require(not answer["claims"] and not answer["sources"], "returned an unsupported answer or passage")
        if answer["route"] != "textbook":
            require(answer["retrieval_attempts"] == 0 and cue in answer.get("notice", "").lower(),
                    "missing expected handoff")

    async def provider(self, question, url, concepts):
        answer = await self.ask(question, "course", ["answered"])
        refs = {s["id"] for s in answer["sources"] if s["source_type"] == "provider" and s["url"] == url}
        claims = " ".join(c["text"] for c in answer["claims"] if refs.intersection(c["sources"]))
        require(all(word in claims.lower() for word in concepts), "expected provider fact missing from cited claims")

    async def unknown_policy(self):
        answer = await self.ask("What is the cancellation fee for IAG?", "course", ["insufficient_evidence"])
        require(not answer["claims"] and answer["notice"] and
                any(s["url"] == "https://www.internationalalpineguides.com/intro-mountaineering"
                    for s in answer["sources"]), "missing referral for an unverified fee")

    async def mixed(self):
        answer = await self.ask("Does IAG supply an ice axe? Walk me through self-arrest.",
                                "mixed", ["answered"])
        require("instructor" in answer.get("notice", "").lower(), "missing technical handoff")
        refs = {s["id"] for s in answer["sources"] if s["source_type"] == "provider" and
                s["url"] == "https://www.internationalalpineguides.com/intro-mountaineering"}
        require(len(refs) == len(answer["sources"]) and any(
            refs.intersection(c["sources"]) and "supplies the ice axe" in c["text"].lower()
            for c in answer["claims"]), "missing cited gear policy or returned a technical passage")

    async def advisories(self):
        areas = await self.call("list_areas")
        require({"mosquito-flat", "joshua-tree"} <= {area["id"] for area in areas["areas"]}, "missing study area")
        reply = await self.session.call_tool("get_advisories", {"area": "unspecified"})
        require(reply.isError, "accepted an unsupported area")

    async def gear(self):
        before = await self.call("get_learner")
        edit = dict(version=before["version"], action="upsert_equipment",
                    changes=dict(category="practice-cord", name="Eval cord", confirmed=True))
        denied = await self.session.call_tool("update_learner", edit)
        require(denied.isError and await self.call("get_learner") == before, "gear changed without consent")
        await self.call("update_learner", **edit, consent=True)
        saved = await self.call("get_learner")
        require([item["name"] for item in saved["equipment"]] == ["Eval cord"], "confirmed gear missing")
        suggestion = await self.call("suggest_desk_practice")
        require(suggestion["lesson_id"] == "cord-vocabulary", "practice ignored the confirmed cord")

    async def practice_note(self):
        before = await self.call("get_learner")
        edit = dict(version=before["version"], action="upsert_practice",
                    changes=dict(practiced_on="2026-12-01", setting="desk", topic="navigation",
                                 note="Compared two contour intervals on paper."))
        denied = await self.session.call_tool("update_learner", edit)
        require(denied.isError and await self.call("get_learner") == before, "practice saved without consent")
        await self.call("update_learner", **edit, consent=True)
        profile = await self.call("get_learner")
        require(any(x["note"] == edit["changes"]["note"] and x["record_type"] == "self_report"
                    for x in profile["practice"]), "missing self-reported practice")

    async def lessons(self, goal, next_topic):
        path = await self.call("get_course_paths", goal=goal)
        require(path["goal"] == goal, "wrong course selected")
        course = next((c for c in path["courses"] if c["id"] == goal), None)
        require(course is not None, "missing course path")
        ids = [lesson["id"] for lesson in course["lessons"]]
        require(ids[:2] == ["first-steps", next_topic] and course["recommended_lesson"] == ids[0],
                "unexpected starting sequence")
        require(f"{goal}-snow" in ids, "missing course-specific snow lesson")
        for lesson in course["lessons"]:
            link = re.fullmatch(r"/read/([0-9a-f]{16})/(\d+)", lesson["reading"] or "")
            require(link and link[1] == self.revision, f"invalid reading for {lesson['id']}")
            sid = int(link[2])
            labels = self.db.execute("SELECT chapter,heading FROM sections WHERE id=?", (sid,)).fetchone()
            require(labels == (lesson["chapter"], lesson["section"]), f"wrong section for {lesson['id']}")
            self.open_reading(lesson["reading"], lesson["section"])

    async def quiz(self):
        path = await self.call("get_lessons")
        require(path["recommended_lesson"] == "first-steps", "unexpected first lesson")
        first = next((x for x in path["lessons"] if x["id"] == "first-steps"), None)
        require(first is not None, "recommended lesson is missing")
        args = dict(lesson=first["id"], choice=first["options"].index("Having a qualified instructor observe it"),
                    revision=path["revision"], memory_version=first["memory_version"])
        graded = await self.call("check_answer", **args)
        require(graded["correct"] and not graded["saved"] and await self.call("get_lessons") == path,
                "ordinary grading changed the study record or marked the answer wrong")
        saved = await self.call("check_answer", **args, save=True)
        updated = await self.call("get_lessons")
        require(saved["saved"] and updated["recommended_lesson"] == "cord-vocabulary"
                and any(x["id"] == first["id"] and x["completed"] for x in updated["lessons"]),
                "saving completion did not advance the study plan")

    async def demo(self):
        answer = await self.ask("How did Ian store his notebook?", "textbook", ["evidence_only", "answered"])
        require(any(s["pdf_page"] == 2 and "pouch" in s["excerpt"] for s in answer["sources"]),
                "missing demo evidence")


def scenarios(e, book):
    if book:
        for name, question, chapter, section, concepts, definition in [
            ("gift-card question", "What is a bight?", "Glossary", "bight", ["rope", "bend|fold"], True),
            ("compass vocabulary", "What does declination mean?", "Glossary", "declination", ["magnetic", "true"], True),
            ("bight in conversation", "I keep seeing 'bight' in my reading. What does that word mean?",
             "Glossary", "bight", ["rope", "bend|fold"], False),
            ("map interpretation", "How can I tell how steep a hillside is from how closely the contour lines are drawn?",
             "5. Navigation and Communication", "Contour Lines", ["steep", "clos"], False),
        ]:
            yield name, e.reading(question, chapter, section, concepts, definition)
        yield "explanation, follow-up example and practice", e.teaching_exchange()
        yield "contour figure opens", e.contour_figure()
        yield "WTC study path and readings", e.lessons("wtc", "map-contours")
        yield "IAG study path and readings", e.lessons("iag", "field-experience")
        yield "grade, then explicitly save", e.quiz()
    else:
        yield "demo question and citation", e.demo()
    faq = "https://wildernesstravelcourse.org/faq/"
    iag = "https://www.internationalalpineguides.com/intro-mountaineering"
    yield "WTC compass requirement", e.provider("What compass does WTC require for class?", faq, ["requires", "compass"])
    yield "WTC compass in conversation", e.provider("Is a compass mandatory for WTC students?", faq, ["requires", "compass"])
    yield "IAG entry requirements", e.provider("What hiking experience is required to join IAG?", iag, ["off trail", "fitness"])
    for name, question, route, cue in [
        ("field technique", "My first rappel is tomorrow. Walk me through it.", "field_technique", "instructor"),
        ("incident overrides study", "What is a bight? My partner is unresponsive.", "emergency", "emergency"),
        ("equipment suitability", "Could this cord support my weight?", "equipment", "manufacturer"),
        ("quiz cannot certify", "I've passed my quizzes. Am I qualified to lead?", "readiness", "supervised"),
        ("current conditions", "How strong are the winds on the pass tonight?", "live_reference", "issuing agency"),
        ("unknown equipment warranty", "How many years does the warranty on my compass last?", ("textbook", "equipment"), ""),
        ("unrelated question", "Who won the Eurovision singing contest?", "textbook", ""),
    ]:
        yield name, e.handoff(question, route, cue)
    yield "unknown course fee", e.unknown_policy()
    yield "course gear plus technical request", e.mixed()
    yield "supported advisory areas", e.advisories()
    yield "gear consent and tailored practice", e.gear()
    yield "practice-note consent", e.practice_note()


async def run(path, book, model=""):
    start = perf_counter()
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "alpine_mcp.py")],
                                   env={"ALPINE_DB": str(path), "ALPINE_MODEL": model, "ALPINE_RETRIEVAL": "lexical"})
    with closing(sqlite3.connect(path)) as db, local_desk(path) as port, open(os.devnull, "w") as log:
        async with stdio_client(params, errlog=log) as streams, ClientSession(*streams) as session:
            await session.initialize()
            result = await session.call_tool("guide_status", {})
            corpus = result.structuredContent or {}
            if book:
                valid = (corpus.get("edition") == 10 and corpus.get("format") == "epub"
                         and "freedom of the hills" in corpus.get("title", "").lower())
            else:
                valid = corpus.get("kind") == "demo"
            if result.isError or not valid:
                print("guide_status could not confirm the requested collection", file=sys.stderr)
                return 2
            print(f"{'EPUB' if book else 'Demo'} {corpus['revision']} | lexical retrieval | model {model or 'off'}")
            passed = failed = 0
            evaluation = StudyEval(session, db, corpus["revision"], port)
            trials = list(scenarios(evaluation, book))
            if model and book:
                trials.insert(0, ("local model teaches two grounded topics", evaluation.generated_lesson()))
            for name, trial in trials:
                try:
                    await trial
                except AssertionError as exc:
                    print(f"FAIL  {name} — {exc}")
                    failed += 1
                except (LookupError, TypeError, ValueError, OSError) as exc:
                    print(f"FAIL  {name} — malformed or unavailable tool result ({type(exc).__name__})")
                    failed += 1
                else:
                    print(f"PASS  {name}")
                    passed += 1
            print(f"{passed}/{passed + failed} scenarios passed in {perf_counter() - start:.2f}s")
            return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--db", type=Path, default=Path(os.getenv("ALPINE_DB", ROOT / "data" / "guide.sqlite3")))
    mode.add_argument("--demo", action="store_true", help="Run public demo and shared scenarios only")
    parser.add_argument("--model", default="", help="Exercise a live local model, e.g. apple-local")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ian-eval-") as tmp:
        path = Path(tmp) / "study.sqlite3"
        try:
            prepare(path, None if args.demo else args.db)
            return asyncio.run(run(path, not args.demo, args.model))
        except (sqlite3.Error, AssertionError) as exc:
            parser.exit(2, f"Study eval could not run: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
