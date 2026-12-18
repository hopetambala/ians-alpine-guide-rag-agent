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
FILLER = set("difference between differ compare define mean meaning textbook study explains explain beginner using used use mountain mountaineering tell describes distinguish please versus show more than one kind kinds some really exactly understand help learn learning teaches".split())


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


def definition_term(question):
    text = question.casefold().strip().rstrip("?.! ")
    # A request to display the matching illustration doesn't change the term.
    text = re.sub(r"[?.!]\s+(?:please )?show (?:me )?(?:the|a) (?:figure|diagram|illustration)(?: in the book)?$", "", text)
    if re.search(r"\bwhat does (?:that|this) (?:word|term|phrase) mean$", text):
        quoted = re.findall(r"""(?<!\w)['“‘"]([\w -]{1,65})['”’"](?!\w)""", text)
        if len(quoted) == 1:
            return quoted[0].strip()
    match = re.fullmatch(r"(?:what (?:is|are)|what's|define) (?:an? |the )?([\w -]{1,65})", text)
    if not match:
        match = re.fullmatch(r"what does (?:an? |the )?([\w -]{1,65}) mean", text)
    if match:
        return re.sub(r" (?:on|in) (?:a|the) (?:topographic )?map$", "", match[1]).strip()
    return None


def is_definition(sentence, term):
    if not term:
        return False
    # The term must be the subject. “Adjusting for X is difficult” does not define X.
    prefix = r"(?:^|[.!?]\s+)(?:(?:an?|the) )?(?:[\w’'-]+[’']s )?(?:magnetic )?"
    return bool(re.search(prefix + re.escape(term) + r"\s+(?:is|are|means?|refers? to)\s", sentence, re.I))


def corrective_terms(question):
    text = question.casefold()
    if re.search(r"\bcamp(?:site| site|ing)", text) and re.search(r"impact|leave no trace|durable surface|protect vegetation", text):
        return ["campsite", "established", "durable", "surfaces"]
    if re.search(r"\b(?:menu|meals?|food)\b", text) and re.search(r"backpack|outing|camp|planning|organize", text):
        return ["menu", "planning", "meals", "food"]
    if re.search(r"\bcontours?\b", text) and re.search(r"spac|steep|slope|closer|close together", text):
        return ["contour", "lines", "spaced", "slopes"]
    if re.search(r"\bcontours?\b", text) and re.search(r"elevation|height|topograph", text):
        return ["contour", "lines", "elevation"]
    return []


READING_TOPIC = re.compile(
    r"^(?:(?:which|what) [\w -]{0,45}?(?:sections?|chapters?|readings?) (?:covers?|lists?|discuss(?:es)?|explains?|mentions?)"
    r"|where (?:can|should|do|could) i (?:read (?:about|up on)|find (?:the section (?:on|about)|information (?:on|about)))"
    r"|where does (?:the book|the textbook|it) (?:cover|discuss|talk about|explain|mention)) (.+?)[?.!]*$",
    re.I,
)


def heading_query(question, tokenize):
    match = READING_TOPIC.fullmatch(question.strip())
    if not match:
        return []
    # Context outside the requested topic often describes the trip or assignment.
    topic = re.split(r"\s+(?:before|during|for) (?:my|our|a|an|the)\s", match[1], maxsplit=1, flags=re.I)[0]
    return list(dict.fromkeys(tokenize(topic)))[:32]


def retrieve(db, question, tokenize, revision, mode="hybrid", *, allow_retry=True):
    definition = definition_term(question)
    terms = list(dict.fromkeys(w for w in tokenize(definition or question) if w not in FILLER))[:32]
    if not terms:
        return [], 0

    def attempt(words, headings_only=False, *, title_pointer=False):
        if headings_only:
            # Every topic token must match the title under SQLite's Porter tokenizer.
            query = "heading : (" + " AND ".join(f'"{w}"' for w in words) + ")"
            rows = db.execute("SELECT rowid FROM epub_fts WHERE epub_fts MATCH ? ORDER BY bm25(epub_fts),rowid LIMIT 64", (query,))
            scores = {row[0]: 1 / (40 + rank) for rank, row in enumerate(rows)}
        else:
            scores = ranked(db, words, mode)
        candidates = []
        for pid, score in scores.items():
            row = db.execute("""SELECT f.body,s.id,s.chapter,s.heading,s.locator FROM epub_fts f
                JOIN sections s ON s.id=f.section WHERE f.rowid=?""", (pid,)).fetchone()
            body_terms = set(tokenize(row["body"]))
            matched = set(words) & body_terms
            heading = set(tokenize(row["heading"]))
            if not headings_only and len(matched | (set(words) & heading)) < max(1, math.ceil(len(words) * .6)):
                continue
            relevance = score + .10 * len(matched)/len(words) + .025 * len(heading & set(words))/len(words)
            if heading == set(words):
                relevance += .18
                if definition and row["chapter"] == "Glossary":
                    relevance += .50
            if is_definition(row["body"], definition):
                relevance += .30
            candidates.append((relevance, pid, row))
        hits, seen = [], set()
        for _, _, row in sorted(candidates, key=lambda c: (-c[0], c[1])):
            sid = row["id"]
            if sid in seen:
                continue
            seen.add(sid)
            sentences = re.split(r"(?<=[.?!])\s+(?=[A-Z])", row["body"])
            best = max(sentences, key=lambda s: (is_definition(s, definition), len(set(tokenize(s)) & set(words)),
                                                 len(set(tokenize(s))) >= 10))
            if title_pointer:
                # A reading-location request is answered by the title itself.
                best = row["heading"]
            hits.append({"id": f"S{len(hits)+1}", "source_type": "epub", "chapter": row["chapter"], "section": row["heading"],
                         "locator": row["locator"], "url": f"/read/{revision}/{sid}",
                         "excerpt": " ".join(best.split()[:48]), "context": row["heading"] if title_pointer else row["body"]})
            if len(hits) == 3:
                break
        return hits
    first = attempt(terms)
    if not allow_retry:
        return first, 1
    title_terms = heading_query(question, tokenize)
    if title_terms:
        return attempt(title_terms, headings_only=True, title_pointer=True) or first, 2
    # "Read a map" can match "Reading a map" through the Porter index even
    # when the body uses different words. Keep the passage for explanation.
    if len(terms) >= 2 and re.match(r"^how (?:do i|can i|to) read\b", question.strip(), re.I):
        return attempt(terms, headings_only=True) or first, 2
    correction = corrective_terms(question)
    # Check the excerpt the learner actually sees. A topic match elsewhere in the chunk is insufficient.
    if correction and not (first and len(set(tokenize(first[0]["excerpt"])) & set(correction)) >= 3):
        corrected = attempt(correction)
        if corrected:
            return corrected, 2
        return first, 2
    if first:
        return first, 1
    for alias, replacement in ALIASES.items():
        if alias in question.lower():
            rewritten = re.sub(re.escape(alias), replacement, question, flags=re.I)
            words = list(dict.fromkeys(w for w in tokenize(rewritten) if w not in FILLER))[:32]
            return attempt(words), 2
    return [], 1
