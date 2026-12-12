"""Lexical retrieval plus a local distributional baseline using chapters as concept dimensions."""
import math
import re
from array import array
from collections import Counter, defaultdict


def unit(values):
    norm = math.sqrt(sum(x * x for x in values)) or 1
    return array("f", (x / norm for x in values))


def projection(terms, profiles, size):
    weights = [0.] * size
    for word, count in Counter(terms).items():
        for dim, value in profiles.get(word, ()):
            weights[dim] += value * (1 + math.log(count))
    return unit(weights)


def sparse(blob):
    return [(i, v) for i, v in enumerate(array("f", blob)) if v]


def build_profiles(db):
    documents = list(db.execute("""SELECT f.rowid, f.terms, f.heading, s.chapter FROM epub_fts f
        JOIN sections s ON s.id=f.section"""))
    names = sorted({row["chapter"] for row in documents})
    totals = Counter()
    counts = defaultdict(Counter)
    for row in documents:
        dim = names.index(row["chapter"])
        for term in set(row["terms"].split()):
            counts[term][dim] += 1
        totals[dim] += 1
    profiles = {}
    for term, freq in counts.items():
        weights = [0.] * len(names)
        # Keep the strongest chapter associations; discount ubiquitous terms.
        for dim, value in freq.items():
            weights[dim] = value / (totals[dim] + 5)
        cutoff = sorted(weights, reverse=True)[min(2, len(names)-1)]
        rarity = math.log1p(len(documents) / sum(freq.values()))
        norm = unit(v if v >= cutoff else 0 for v in weights)
        blob = array("f", (v * rarity for v in norm)).tobytes()
        db.execute("INSERT INTO profiles VALUES (?,?)", (term, blob))
        profiles[term] = sparse(blob)
    for row in documents:
        vec = projection((row["terms"] + " " + row["heading"]).split(), profiles, len(names))
        db.execute("INSERT INTO vectors VALUES (?,?)", (row["rowid"], vec.tobytes()))


ALIASES = {"rope ends": "working standing end", "map reading": "navigation map",
           "clothes": "clothing layers", "physical fitness": "conditioning physical preparation",
           "gear checklist": "equipment essentials", "rope vocabulary": "knots bends hitches"}
FILLER = set("difference between differ compare define mean meaning textbook study explains explain beginner using used use mountain mountaineering tell describes distinguish please versus".split())


def ranked(db, terms, mode):
    query = " OR ".join(f'"{w}"' for w in terms)
    lexical = [] if mode == "semantic" else [r[0] for r in db.execute(
        "SELECT rowid FROM epub_fts WHERE epub_fts MATCH ? ORDER BY bm25(epub_fts,2,1),rowid LIMIT 64", (query,))]
    semantic = []
    if mode != "lexical":
        rows = db.execute("SELECT term,weights FROM profiles WHERE term IN (" + ",".join("?" for _ in terms) + ")", terms).fetchall()
        if rows:
            vector = projection(terms, {r[0]: sparse(r[1]) for r in rows}, len(rows[0][1]) // 4)
            scores = ((sum(a*b for a, b in zip(vector, array("f", blob))), pid)
                      for pid, blob in db.execute("SELECT passage,weights FROM vectors"))
            semantic = [pid for _, pid in sorted(scores, key=lambda pair: (-pair[0], pair[1]))[:64]]
    fusion = Counter()
    for ranking in (lexical, semantic):
        for rank, pid in enumerate(ranking):
            fusion[pid] += 1 / (40 + rank)
    return fusion


def retrieve(db, question, tokenize, revision, mode="hybrid"):
    terms = list(dict.fromkeys(w for w in tokenize(question) if w not in FILLER))[:32]
    if not terms:
        return [], 0
    definition = re.match(r"^(?:what (?:is|are)|define|what does)\b", question.strip(), re.I)
    def attempt(words):
        scores = ranked(db, words, mode)
        candidates = []
        for pid, score in scores.items():
            row = db.execute("""SELECT f.body,s.id,s.chapter,s.heading,s.locator FROM epub_fts f
                JOIN sections s ON s.id=f.section WHERE f.rowid=?""", (pid,)).fetchone()
            body_terms = set(tokenize(row["body"]))
            matched = set(words) & body_terms
            heading = set(tokenize(row["heading"]))
            if len(matched | (set(words) & heading)) < max(1, math.ceil(len(words) * .6)):
                continue
            relevance = score + .10 * len(matched)/len(words) + .025 * len(heading & set(words))/len(words)
            if heading == set(words):
                relevance += .18
                if definition and row["chapter"] == "Glossary":
                    relevance += .12
            candidates.append((relevance, pid, row))
        hits, seen = [], set()
        for _, _, row in sorted(candidates, key=lambda c: (-c[0], c[1])):
            sid = row["id"]
            if sid in seen:
                continue
            seen.add(sid)
            sentences = re.split(r"(?<=[.?!])\s+(?=[A-Z])", row["body"])
            best = max(sentences, key=lambda s: (len(set(tokenize(s)) & set(words)), len(set(tokenize(s))) >= 10))
            hits.append({"id": f"S{len(hits)+1}", "chapter": row["chapter"], "section": row["heading"],
                         "locator": row["locator"], "url": f"/read/{revision}/{sid}",
                         "excerpt": " ".join(best.split()[:48]), "context": row["body"]})
            if len(hits) == 3:
                break
        return hits
    first = attempt(terms)
    if first:
        return first, 1
    for alias, replacement in ALIASES.items():
        if alias in question.lower():
            rewritten = re.sub(re.escape(alias), replacement, question, flags=re.I)
            words = list(dict.fromkeys(w for w in tokenize(rewritten) if w not in FILLER))[:32]
            return attempt(words), 2
    return [], 1
