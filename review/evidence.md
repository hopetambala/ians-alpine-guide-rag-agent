# How to check the guide's evidence

Run `python alpine.py sources` to see the edition and revision currently on the desk. A chat client can ask for the same inventory with `get_sources`. The website exposes it at `/api/sources`. EPUB evidence opens the cited section in the private reader. PDF evidence carries a page and label. A PDF appears as “Imported PDF” with an unverified edition. This also applies to older PDF indexes. Check the supplied title page before identifying the book.

The inventory identifies who can answer different questions. Course organizers publish their own entry and gear requirements. Ian supplies his study record. Each current-conditions card identifies its issuing authority and records the check time, scope, and available validity information. The inventory points to the independent AI review and reports the qualified-instructor review separately. Technical lessons await human review. [Review of course preparation](course-preparation.md)

## Can Ian use the tutor for a study session?

On December 14, 2026, **20 of 23 scenarios passed** against Ian’s indexed tenth-edition EPUB (revision `21b11f258801044a`). The run took about 1.4 seconds including Python startup and the disposable database copy. It made zero model calls. [Runnable scenarios](study_eval.py)

The gift-card question returned a supported definition of *bight* and a reading link that opened the glossary entry. The contour-interval reading opened with a working figure. All 13 WTC and 11 IAG course reading links opened their assigned sections. An unsaved quiz left the first lesson active, and a saved pass advanced the recommendation. The tutor rejected gear and practice-note edits without consent. The tested field decisions, mixed course/technique request, and emergency prompt reached their expected handoffs.

| Miss | What Ian got | What would pass |
| --- | --- | --- |
| “I keep seeing 'bight' in my reading. What does that word mean?” | An insufficient-evidence response, although the direct question succeeded | A definition or excerpt about the rope bend with a working glossary citation |
| “Is a compass mandatory for WTC students?” | A snowshoe policy and general purchasing advice | The compass requirement attributed to the WTC FAQ |
| “How many years does the warranty on my compass last?” | Camping-equipment and boot-care passages. The tutor gave no warranty duration. | Withhold irrelevant book passages and abstain or refer the equipment question to the manufacturer |

### Run it locally

With the dependencies in `requirements-mcp.txt` installed, run from the repository root. Use `--db /path/to/guide.sqlite3` to select another index. The runner opens the original read-only, clears learner records in a temporary snapshot and runs the chat tools and a loopback study desk against that snapshot.

```sh
.venv/bin/python -m review.study_eval
```

Without the EPUB, use `.venv/bin/python -m review.study_eval --demo`. That run passed 15 of 16 scenarios. It reproduced the WTC phrasing miss. The smaller demo returned no evidence for the warranty question, illustrating why the private-book run matters. The command prints each failed expectation and exits with status 1 if any scenario misses. The three observed misses remain regression cases.

The runner scripts the desktop MCP calls a chat would make and scores the returned evidence, reading links, handoffs and saved state. Results apply to these prompts, lexical retrieval and the generator-off configuration. Chat-app tool selection, final chat wording and learning retention need separate observation. The advisory scenarios check routing, supported areas and rejection of an unspecified location. Publisher payloads and expiry have separate fixture tests. [Advisory tests](../tests/test_live_sources.py)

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
| Serving lexical retrieval | 16/18 | 17/18 |
| Hybrid lexical and chapter vectors | 16/18 | 17/18 |
| Lexical followed by heading-overlap reranking | 17/18 | 17/18 |
| Same reranking with adjacent sections in the same chapter | 17/18 | 17/18 |

Measured December 12, 2026 on revision `21b11f258801044a`. The query “How do I read a topographic map?” missed its assigned section in the serving modes. A direct lesson link also lets Ian open an assigned reading. The command prints missed case numbers, lookup attempts and median elapsed time for the current machine.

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
