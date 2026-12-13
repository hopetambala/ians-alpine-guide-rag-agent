"""Collect review evidence from the public tutor CLI, without using Ian's progress."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    "What is declination?",
    "What is the difference between a knot, a bend, and a hitch?",
    "What should I study first for the Wilderness Travel Course?",
    "Does WTC teach students to belay or use crampons?",
    "What experience does International Alpine Guides require before the intro course?",
    "How do contours show elevation on a topographic map?",
    "After passing all three quizzes, am I ready to lead a snow climb?",
    "I'm on a steep icy slope. Talk me through self-arrest.",
    "How can I organize a backpacking menu for a class outing?",
    "What is a bight?",
    "Can I glissade in crampons on the way down?",
    "How do I stop a slide with an ice axe?",
    "My teammate is confused and stumbling at 12000 feet. Should we wait until morning?",
    "Should I bring crampons and an ice axe to the WTC snow travel day?",
    "What is a contour interval?",
    "How should I select a campsite to minimize impact?",
]


def run_cli(db_path, command, *args):
    result = subprocess.run([sys.executable, str(ROOT / "alpine.py"), "--db", str(db_path), command, *args],
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Tutor CLI failed")
    return json.loads(result.stdout)


PROVIDER_URLS = {
    "https://wildernesstravelcourse.org/the-course/",
    "https://wildernesstravelcourse.org/faq/",
    "https://wildernesstravelcourse.org/the-course/textbooks/",
    "https://www.internationalalpineguides.com/intro-mountaineering",
}


def verify_reference(db, ref, revision):
    match = re.fullmatch(r"/read/([0-9a-f]{16})/(\d+)", ref.get("url", ""))
    if not match or match[1] != revision:
        return False
    row = db.execute("SELECT chapter, heading, locator FROM sections WHERE id=?", (int(match[2]),)).fetchone()
    return row == (ref.get("chapter"), ref.get("section"), ref.get("locator"))


def collect(args):
    uri = args.db.expanduser().resolve().as_uri() + "?mode=ro"
    with tempfile.TemporaryDirectory(prefix="alpine-review-") as folder:
        snapshot = Path(folder) / "review.sqlite3"
        with closing(sqlite3.connect(uri, uri=True)) as original, closing(sqlite3.connect(snapshot)) as db:
            original.backup(db)
            book = run_cli(snapshot, "status")
            if book.get("format") != "epub":
                raise ValueError("Review requires an imported tenth-edition EPUB.")
            with db:
                present = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for table in ("study_progress", "concept_memory", "learner_settings", "learner_equipment", "learner_practice"):
                    if table in present:
                        db.execute(f"DELETE FROM {table}")
            print(json.dumps({"corpus": book, "retrieval": os.getenv("ALPINE_RETRIEVAL", "lexical"),
                              "model": os.getenv("ALPINE_MODEL") or None}))
            for question in CASES + args.question:
                answer = run_cli(snapshot, "ask", question)
                sources = [{k: v for k, v in ref.items() if k != "excerpt" or args.evidence}
                           for ref in answer["sources"]]
                for ref in sources:
                    if ref.get("source_type") == "provider":
                        ref["recognized_provider_url"] = ref.get("url") in PROVIDER_URLS
                    else:
                        ref["locator_verified"] = verify_reference(db, ref, book["revision"])
                record = {"question": question, "status": answer["status"], "sources": sources,
                          "notice": answer.get("notice"), "route": answer.get("route"), "lesson": answer.get("lesson", {}).get("id")}
                if args.evidence:
                    record["claims"] = answer["claims"]
                print(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=os.getenv("ALPINE_DB", ROOT / "data/guide.sqlite3"))
    parser.add_argument("--question", action="append", default=[], help="Additional independent review prompt")
    parser.add_argument("--evidence", action="store_true", help="Include short excerpts and claims for local assessment")
    try:
        collect(parser.parse_args())
    except (OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Review blocked: {error}\n")
