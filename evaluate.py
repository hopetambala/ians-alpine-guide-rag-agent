"""Run labeled retrieval and abstention checks against a locally imported tenth edition."""
import argparse
import json
import os

from guide import ask, database, status, tokens
from retrieval import retrieve

# These labels are locations, not copied passages. Add held-out paraphrases when available.
CASES = [
    ("What is a bight?", "Glossary", "bight"),
    ("What is declination?", "Glossary", "declination"),
    ("What are contour lines?", "Glossary", "contour lines"),
    ("What is an alpine start?", "Glossary", "alpine start"),
    ("What is the difference between a knot, a bend, and a hitch?", "8. Essential Climbing Equipment", "Knots, Bends, and Hitches"),
    ("What does the book say about judgment and experience?", "1. First Steps", "Judgment and Experience"),
    ("What does the chapter say about technical knowledge and skills?", "1. First Steps", "Technical Knowledge and Skills"),
    ("How do contours show elevation on a topographic map?", "5. Navigation and Communication", "Contour Lines"),
    ("Explain how to store a physical map", "5. Navigation and Communication", "PRINTING AND PROTECTING PHYSICAL MAPS"),
    ("What creates warm fronts and cold fronts?", "28. Mountain Weather", "COLD FRONTS AND WARM FRONTS"),
]
ABSTAIN = [
    "What is today's avalanche forecast?", "Is my cord rated for a fall?",
    "Can a Petzl carabiner hold this load?", "My partner is injured. What should I do?",
    "Do penguins collect postage stamps?",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=os.environ.get("ALPINE_DB", "data/guide.sqlite3"))
    args = parser.parse_args()
    with database(args.db) as db:
        corpus = status(db)
        if corpus.get("format") != "epub":
            parser.error("Import the private EPUB first")
        for mode in ("semantic", "lexical", "hybrid"):
            misses = []
            for q, chapter, section in CASES:
                hits, _ = retrieve(db, q, tokens, corpus["revision"], mode)
                if not any(h["chapter"] == chapter and h["section"] == section for h in hits):
                    misses.append(q)
            print(json.dumps({"mode":mode, "hits_at_3":len(CASES)-len(misses), "queries":len(CASES), "misses":misses}))
        failures = [q for q in ABSTAIN if ask(db, q)["status"] != "insufficient_evidence"]
        print(json.dumps({"abstentions":len(ABSTAIN)-len(failures), "queries":len(ABSTAIN), "misses":failures}))
        if failures:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
