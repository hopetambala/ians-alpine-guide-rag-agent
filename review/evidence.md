# How to check the guide's evidence

Run `python alpine.py sources` to see the edition and revision currently on the desk. A chat client can ask for the same inventory with `get_sources`. The website exposes it at `/api/sources`. EPUB evidence opens the cited section in the private reader. PDF evidence carries a page and label. A PDF appears as “Imported PDF” with an unverified edition. This also applies to older PDF indexes. Check the supplied title page before identifying the book.

The inventory identifies who can answer different questions. Course organizers publish their own entry and gear requirements. Ian supplies his study record. Each current-conditions card identifies its issuing authority and records the check time, scope, and available validity information. The inventory points to the independent AI review and reports the qualified-instructor review separately. Technical lessons await human review. [Review of course preparation](course-preparation.md)

## Gift and study desk checks on December 17, 2026

I decoded both card images locally and checked the PDF links. Only the private card contained the unlock information. The published encrypted file matched the local package byte for byte. In Chromium I opened the invitation, replayed and skipped the animation, then tested the download on loopback. The EPUB matched the purchased file. Importing it into a new temporary database reproduced revision `21b11f258801044a` with 28 chapters and 1,409 sections.

| Check from the project root | Result |
| --- | --- |
| `.venv/bin/python -m unittest discover -s tests -v` | 61 passed, including a mobile and desktop browser check |
| `.venv/bin/python -m review.study_eval` | 24/24 with generation disabled |
| `.venv/bin/python -m review.study_eval --model apple-local` | 25/25 on the preparation Mac |
| `.venv/bin/python -m review.study_eval --demo` | 16/16 without the purchased book |
| `.venv/bin/python evaluate.py` | Lexical and hybrid each found 10/10 readings in the top three. The experimental chapter-vector mode found 2/10. All five abstention checks passed. |
| `.venv/bin/python -m review.compare_sections` | Default retrieval found all 18 assigned readings in the top three. See the comparison below. |
| `ALPINE_MODEL="" .venv/bin/python review/probe.py` | All 19 source locations across 16 prompts matched the book index or a recognized provider URL. |
| `node tests/verify_gift_download.cjs data/for-ian/*.epub gift/book.enc data/gift-book.key` | Download bytes, tamper rejection and retry passed. |
| `.venv/bin/python gift_page.py --output public/index.html` | Standalone invitation built successfully. |

The desk and reading changes are in `site/index.html`, `site/site.js`, `site/style.css`, `reader.py` and `retrieval.py`. Regression tests and automation are in `tests/test_desk.py`, `tests/test_epub.py` and `.github/workflows/checks.yml`. The setup and results are in `README.md` and `review/evidence.md`. Ian’s own chat connection and a qualified instructor’s review are still unverified.

## Can Ian use the tutor for a study session?

On December 14, 2026, **24 of 24 generator-off scenarios passed** against Ian’s indexed tenth-edition EPUB (revision `21b11f258801044a`). The same study suite with the Mac’s on-device model enabled passed 25 of 25 scenarios, including an additional check for generated, cited explanations in the opening lesson and a navigation question. The contour follow-up checks an authored worked example and opens the cited book figure. These counts refer to scripted scenarios. [Runnable scenarios](study_eval.py)

The gift-card question returned a supported definition of *bight* and a reading link that opened the glossary entry. The contour-interval reading opened with a working figure. All 13 WTC and 11 IAG course reading links opened their assigned sections. An unsaved quiz left the first lesson active, and a saved pass advanced the recommendation. The tutor rejected gear and practice-note edits without consent. The tested field decisions, mixed course/technique request, and emergency prompt reached their expected handoffs.

The [Chromium check](../tests/test_desk.py) uses synthetic readings on a temporary desk. It opens the gift, follows a citation, grades without saving, saves a miss, checks that an older tab can recover the current question, and finishes the review after a reload. It also checks the progress count and a bookmarked lesson. [Installation and test commands](../README.md#for-someone-maintaining-the-gift)

The runner also checks three questions that missed in the first evaluation. The quoted term in “I keep seeing ‘bight’ in my reading. What does that word mean?” now opens the glossary. A question about whether a compass is mandatory links to the WTC compass requirement, and a product warranty question refers Ian to the manufacturer.

### Run it locally

With the dependencies in `requirements-mcp.txt` installed, run from the repository root. Use `--db /path/to/guide.sqlite3` to select another index. The runner opens the original read-only, clears learner records in a temporary snapshot and runs the chat tools and a loopback study desk against that snapshot.

```sh
.venv/bin/python -m review.study_eval
.venv/bin/python -m review.study_eval --model apple-local
```

Without the EPUB, use `.venv/bin/python -m review.study_eval --demo`. All 16 demo scenarios passed. The command prints each failed expectation and exits with status 1 if any scenario misses.

The runner scripts the desktop MCP calls a chat would make and scores the returned evidence, reading links, handoffs and saved state. Results apply to these prompts and lexical retrieval. Only the model-enabled run exercises local generation. Chat-app tool selection, final chat wording and learning retention need separate observation. The advisory scenarios check routing, supported areas and rejection of an unspecified location. Publisher payloads and expiry have separate fixture tests. [Advisory tests](../tests/test_live_sources.py)

## Reproduce the retrieval comparison

From the project root with the private 10th-edition EPUB imported, run the following commands. Override the default index with `--db /path/to/guide.sqlite3`.

```sh
python evaluate.py
python -m review.compare_sections
```

The second command reads the index in a single read-only transaction. Each method gets the same 18 questions and three section slots per question. A hit requires the exact labeled chapter and section. These are development cases. Some prompts informed the reading-location retry. An alternative section may be helpful even if it misses the label.

| Method | Labeled section first | Labeled section in top three |
|---|---:|---:|
| SQLite FTS5 BM25 alone | 12/18 | 17/18 |
| Serving lexical retrieval | 17/18 | 18/18 |
| Hybrid lexical and chapter vectors | 17/18 | 18/18 |
| Lexical followed by heading-overlap reranking | 18/18 | 18/18 |
| Same reranking with adjacent sections in the same chapter | 18/18 | 18/18 |

Measured December 17, 2026 on revision `21b11f258801044a`. The December 12 run missed “How do I read a topographic map?” in both serving modes. That question motivated a second search for a heading that matches all the terms after stemming. The tutor now finds “Reading a Topographic Map” and returns a passage from it. This is a regression check on a known example. The command prints missed case numbers, lookup attempts and median elapsed time for the current machine.

Keep lexical retrieval as the default. Hybrid had the same hit counts and took longer on this index. Adding adjacent sections provided no gain over the identical reranker alone. The adjacency experiment traverses the EPUB's existing section order. An evaluation of Microsoft GraphRAG would require an entity/community index and a configured model. No such index or model was available for this comparison.

## Diagnose a request locally

Prepend `ALPINE_TRACE=1` to a normal guide command to write one JSON event per completed question to standard error. A CLI example follows.

```sh
ALPINE_TRACE=1 python alpine.py ask "Where can I read about practicing with a compass?"
```

The event contains elapsed milliseconds, a route and outcome, retrieval-attempt count when available, claim count, the revision, and restricted location identifiers such as a section number or course provider ID. The event omits questions, excerpts, filenames, learner notes, and raw URLs. Tracing is off by default. The ordinary answer still prints on standard output. The guide does not retain these events itself.

## Compare Microsoft GraphRAG on the same edition

The open question is whether entity and relationship retrieval improves source selection when a question uses different words from the book's headings. The optional harness calls the actual Local Search context builder and scores its returned text units. It does not ask an answer model to grade its own prose. The adapter targets Microsoft's v3.3.0 API. The export and document-matching code have fixture tests. A full Microsoft model and index run is pending. [Pinned context builder](https://github.com/microsoft/graphrag/blob/v3.3.0/packages/graphrag/graphrag/query/structured_search/local_search/mixed_context.py)

1. Use a separate GraphRAG environment with version 3.3.0 and a corpus you have permission to index. For the private book, keep the working directory outside this repository and point the chat and embedding models at local services. GraphRAG indexing uses both models and can consume substantial compute. Record their versions, chunk settings, index time, and hardware. [Microsoft setup guide](https://microsoft.github.io/graphrag/get_started/)
2. From the guide project root, create one document per searchable section using the command below. It writes chapter, heading and indexed passages into a new private directory. The normal app never creates this export.

```sh
python -m review.graphrag_compare --db data/guide.sqlite3 --write-input "$HOME/alpine-graph-study/input"
graphrag init --root "$HOME/alpine-graph-study"
```

3. Set the two local model endpoints in the experiment's generated settings, select the text input directory, and retain the default Parquet outputs. Run the index command, then set up the official Local Search notebook against that output and its entity vector store. Stop after creating the notebook's `context_builder`. [Local Search notebook](https://microsoft.github.io/graphrag/examples_notebooks/local_search/) · [Output table schema](https://microsoft.github.io/graphrag/index/outputs/)

```sh
graphrag index --root "$HOME/alpine-graph-study"
```

4. Add this cell to that notebook. Set `guide_dir` to the local checkout. The comparator verifies every exported document against the guide's current edition before scoring. It counts the first three distinct sections in each retrieval context. Unmapped or ambiguous text units stop the run.

```python
import json
import sys
from pathlib import Path
import pandas as pd

guide_dir = Path("/path/to/ians-alpine-guide")
output = Path.home() / "alpine-graph-study" / "output"
sys.path.insert(0, str(guide_dir))
from review.graphrag_compare import compare_local_search

result = compare_local_search(
    guide_dir / "data/guide.sqlite3",
    context_builder,
    {"max_context_tokens": 8000, "text_unit_prop": 0.5, "community_prop": 0.25},
    pd.read_parquet(output / "documents.parquet"),
    pd.read_parquet(output / "text_units.parquet"),
)
print(json.dumps(result, indent=2))
```

The resulting report places actual GraphRAG results beside the SQLite runs. It includes top-one and top-three hits, missed case numbers and median retrieval latency. Promotion would also require better evidence on unseen paraphrases, verified source applicability, and comparable safety behavior. This small section-label set does not measure global thematic summaries.
