"""Compare fixed-depth retrieval on the local tenth-edition index without writing book or learner data."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter

from evaluate import CASES
from guide import status, tokens
from retrieval import FILLER, retrieve

CAMP = "3. Camping, Food, and Water"
NAV = "5. Navigation and Communication"
# Each case has one labeled section. Other relevant readings receive no credit.
COURSE_CASES = [
    ("Which reading covers packaging food before a backpacking trip?", CAMP, "PLANNING AND PACKAGING FOOD"),
    ("Where does the book cover protecting stored food from animals?", CAMP, "PROTECTING FOOD FROM ANIMALS"),
    ("Which section covers cleaning outdoor clothing?", "2. Clothing and Equipment", "CLEANING OUTDOOR CLOTHING"),
    ("Where can I read about practicing with a compass?", NAV, "PRACTICING WITH A COMPASS"),
    ("How do I read a topographic map?", NAV, "READING A TOPOGRAPHIC MAP"),
    ("Which section lists the components of fitness?", "4. Conditioning", "Components of Fitness"),
    ("Where does the book talk about minimizing campfire impacts?", "7. Protecting the Outdoors", "5. MINIMIZE CAMPFIRE IMPACTS"),
    ("Which snow climbing section discusses snowshoes?", "16. Basic Snow and Ice Climbing", "SNOWSHOES"),
]


def naive(db, question):
    """FTS relevance alone without glossary, heading, or coverage reranking."""
    terms = list(dict.fromkeys(tokens(question)))[:32]
    if not terms:
        return [], 0
    query = " OR ".join(f'"{term}"' for term in terms)
    rows = db.execute("""SELECT s.chapter,s.heading FROM epub_fts
        JOIN sections s ON s.id=epub_fts.section WHERE epub_fts MATCH ?
        ORDER BY bm25(epub_fts),epub_fts.rowid""", (query,))
    hits = []
    for row in rows:
        location = (row["chapter"], row["heading"])
        if location not in hits:
            hits.append(location)
        if len(hits) == 3:
            break
    return hits, 1


def rerank(db, question, hits, neighbors):
    """Use heading coverage to rank seeds and optionally their immediate in-chapter neighbors."""
    terms = set(tokens(question)) - FILLER
    if not terms:
        return []
    candidates = {}
    for rank, hit in enumerate(hits):
        sid = int(hit["url"].rsplit("/", 1)[-1])
        candidates[sid] = (hit["chapter"], hit["section"], rank)
    if neighbors:
        for sid, (chapter, _, rank) in list(candidates.items()):
            rows = db.execute("SELECT id, heading FROM sections WHERE chapter=? AND id IN (?,?)",
                              (chapter, sid - 1, sid + 1))
            for neighbor, heading in rows:
                # Preserve seed order on ties. Further ties use physical section order.
                candidates.setdefault(neighbor, (chapter, heading, rank + len(hits)))
    def order(item):
        sid, (_, heading, rank) = item
        return -len(set(tokens(heading)) & terms), rank, sid
    return [(chapter, heading) for _, (chapter, heading, _) in sorted(candidates.items(), key=order)[:3]]


def compare(db):
    db.execute("BEGIN")
    corpus = status(db)
    if corpus.get("format") != "epub" or corpus.get("edition") != 10:
        raise ValueError("Import the tenth-edition EPUB to run the section benchmark.")
    revision = corpus["revision"]
    cases = CASES + COURSE_CASES
    for _, chapter, heading in cases:
        if not db.execute("SELECT 1 FROM sections WHERE chapter=? AND heading=?", (chapter, heading)).fetchone():
            raise ValueError("The benchmark labels do not match this EPUB index.")
    results = {}
    for mode, adapter in [("fts", "baseline"), ("lexical", "baseline"), ("hybrid", "baseline"),
                          ("lexical", "heading"), ("lexical", "heading_neighbors")]:
        first = top_three = attempts = 0
        timings = []
        misses = []
        for number, (question, chapter, heading) in enumerate(cases, 1):
            start = perf_counter()
            if mode == "fts":
                locations, count = naive(db, question)
            else:
                hits, count = retrieve(db, question, tokens, revision, mode)
                locations = [(hit["chapter"], hit["section"]) for hit in hits]
                if adapter != "baseline":
                    locations = rerank(db, question, hits, adapter == "heading_neighbors")
            timings.append((perf_counter() - start) * 1000)
            target = (chapter, heading)
            first += bool(locations) and locations[0] == target
            top_three += target in locations
            attempts += count
            if target not in locations:
                misses.append(number)
        results[f"{mode}_{adapter}"] = {"hits_at_1": first, "hits_at_3": top_three,
            "lookup_attempts": attempts, "median_ms": round(median(timings), 2), "missed_case_ids": misses}
    return {"revision": revision, "cases": len(cases), "depth": 3, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=os.environ.get("ALPINE_DB", "data/guide.sqlite3"))
    args = parser.parse_args()
    uri = Path(args.db).resolve().as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            print(json.dumps(compare(db), indent=2))
    except (ValueError, sqlite3.Error) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
