"""Compare a configured Microsoft GraphRAG Local Search context builder to the guide's EPUB search."""
import argparse
import hashlib
import json
import os
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from guide import status
from review.compare_sections import CASES, COURSE_CASES, compare


def section_documents(db):
    """Give both systems the same searchable passages, including the original chapter and heading."""
    corpus = status(db)
    revision = corpus.get("revision")
    if corpus.get("format") != "epub":
        raise ValueError("An imported EPUB is required")
    passages = defaultdict(list)
    for sid, body in db.execute("SELECT section,body FROM epub_fts ORDER BY rowid"):
        passages[sid].append(body)
    documents = {}
    for sid, chapter, heading in db.execute("SELECT id,chapter,heading FROM sections ORDER BY id"):
        if sid in passages:
            name = f"{revision}-section-{sid}.txt"
            documents[name] = ((chapter, heading), "\n\n".join([chapter, heading] + passages[sid]))
    return documents


def read_index(path):
    connection = sqlite3.connect(Path(path).expanduser().resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def export_inputs(db_path, folder):
    """Explicit opt-in to a new private directory. Never overwrite another experiment."""
    folder = Path(folder).expanduser().resolve()
    folder.parent.mkdir(parents=True, exist_ok=True)
    if folder.exists():
        raise ValueError("Choose a new input directory to keep existing work intact.")
    with closing(read_index(db_path)) as db, TemporaryDirectory(dir=folder.parent) as staging:
        db.execute("BEGIN")
        documents = section_documents(db)
        new_folder = Path(staging) / "input"
        new_folder.mkdir(mode=0o700)
        for name, (_, content) in documents.items():
            (new_folder / name).write_text(content, encoding="utf-8")
        new_folder.rename(folder)
    return len(documents)


def digest(text):
    return hashlib.sha256(" ".join(text.split()).encode()).digest()


def source_lookup(expected, documents, text_units):
    """Join official output tables after verifying every indexed document against the active edition."""
    locations = {}
    seen = set()
    for record in documents:
        name = record["title"]
        if name not in expected or name in seen or digest(record["text"]) != digest(expected[name][1]):
            raise ValueError("GraphRAG documents differ from the section export. Rebuild the matching index.")
        seen.add(name)
        locations[record["id"]] = expected[name][0]
    if seen != set(expected):
        raise ValueError("GraphRAG documents are missing exported sections.")
    by_text = defaultdict(set)
    for unit in text_units:
        by_text[digest(unit["text"])].add(locations[unit["document_id"]])
    return by_text


def ranked_sources(by_text, context_rows):
    ranking = []
    for row in context_rows:
        if not row.get("in_context", True):
            continue
        locations = by_text.get(digest(row["text"]), set())
        if len(locations) != 1:
            raise ValueError("Cannot uniquely map a GraphRAG context source to the indexed section.")
        location = next(iter(locations))
        if location not in ranking:
            ranking.append(location)
        if len(ranking) == 3:
            break
    return ranking


def compare_local_search(db_path, context_builder, context_params, documents, text_units):
    """Use the objects/dataframes in Microsoft's Local Search notebook, without generating an answer."""
    with closing(read_index(db_path)) as db:
        result = compare(db)
        by_text = source_lookup(section_documents(db), documents.to_dict("records"), text_units.to_dict("records"))
    first = top_three = 0
    misses = []
    timings = []
    options = dict(context_params, return_candidate_context=False)
    for case_id, (question, chapter, heading) in enumerate(CASES + COURSE_CASES, 1):
        started = perf_counter()
        context = context_builder.build_context(query=question, **options)
        sources = context.context_records.get("sources")
        ranking = ranked_sources(by_text, sources.to_dict("records") if sources is not None else [])
        timings.append((perf_counter() - started) * 1000)
        target = (chapter, heading)
        first += bool(ranking) and ranking[0] == target
        top_three += target in ranking
        if target not in ranking:
            misses.append(case_id)
    result["results"]["microsoft_graphrag_local"] = {"hits_at_1": first, "hits_at_3": top_three,
        "median_ms": round(median(timings), 2), "missed_case_ids": misses}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create local text inputs for a separately configured GraphRAG experiment.")
    parser.add_argument("--db", default=os.environ.get("ALPINE_DB", "data/guide.sqlite3"))
    parser.add_argument("--write-input", required=True, help="New private directory for the permission-cleared texts")
    args = parser.parse_args()
    try:
        count = export_inputs(args.db, args.write_input)
        print(json.dumps({"exported_sections": count}))
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, str(error) + "\n")
