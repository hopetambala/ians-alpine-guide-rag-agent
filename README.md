# Ian’s Alpine Guide

A private, local-first mountaineering study desk for Ian and his agent. It builds a searchable course companion from Ian’s copy of *Mountaineering: The Freedom of the Hills*, tenth edition. The website offers a three-lesson beginner pathway, clickable source readings, an accessory-cord vocabulary exercise, knowledge checks, and optional saved progress.

## Open the study desk

From the repository root, use Python 3.10+ with SQLite FTS5. The EPUB path accepts either a zipped book or the unpacked directory supplied with this project.

```sh
python3 alpine.py ingest "/path/to/Mountaineering: The Freedom of the Hills, 10th Edition.epub"
python3 alpine.py serve
```

Open [Ian’s study desk](http://127.0.0.1:8741). An existing import survives a restart. The bookstore file, figures, search database and learner records stay local and are excluded from Git. Import a copy you have permission to use. The repository contains the software and original exercises. Distribution rights for the textbook have not been established.

Start with **Plan your learning** or select **Get to know your practice cord**. Open the assigned reading, try the desk exercise, and check your answer. Select the save checkbox to remember this result on this computer. A missed concept takes priority on the next visit, with a link back to the reading and a different question. A correct saved follow-up clears the review. With the box unchecked, the guide grades your answer privately for that attempt and leaves your saved progress alone. Quiz results record study progress. A qualified instructor must review the technical curriculum before instructional release.

## Use the tutor

```sh
python3 alpine.py status
python3 alpine.py ask "What should I practice with my accessory cord?"
python3 alpine.py ask "What is the difference between a knot, a bend, and a hitch?"
python3 alpine.py ask "What is declination?"
```

Each EPUB reference contains chapter, section, the original locator, and a revision-bound reader link. The reader displays the surrounding section with its figures and captions. Numbered chapters, the ratings appendix and the glossary are searchable. Introductory matter, acknowledgements, resources and the back-of-book index are outside the search collection. EPUB metadata identifies the edition; it does not authenticate the source.

Give Ian’s agent this prompt while the service is running on the same computer:

> Read http://127.0.0.1:8741/llms.txt and its API schema. Help me study the next lesson. Cite the source section when answering textbook questions. Ask me before saving a knowledge check.

The API exposes collection status, lesson recommendations, quiz checking, and retrieval. Agents can also use the CLI. Hosted agents require an independently configured local bridge. Sending excerpts to a hosted agent shares them with its provider. The built-in service and its optional Ollama integration use loopback.

## Retrieval and models

The default EPUB retriever uses lexical BM25, section titles and an overlap check. It can reformulate an unsuccessful query once. To compare the optional local vector and fusion modes, run:

```sh
ALPINE_RETRIEVAL=hybrid python3 alpine.py ask "What are contour lines?"
python3 evaluate.py
```

The tutor answers supported glossary questions and the introductory knot comparison directly. Most open-ended questions return passages to review. Recognized equipment-suitability, emergency and current-condition requests redirect. These routing rules have limited coverage. For a field decision, use qualified instruction, exact manufacturer guidance, and current local sources as appropriate.

If Ollama is installed, download a local model and enable its adapter:

```sh
ollama pull qwen2.5:3b
ALPINE_MODEL=qwen2.5:3b python3 alpine.py serve
```

EPUB model answers require valid citations and short source-backed text. A failed model or failed verification falls back to excerpts. The original demo and PDF routes retain their existing response contract.

## Alternative inputs and verification

Use a separate database to try the two original notebook pages. Importing a new collection replaces the active index atomically.

```sh
python3 alpine.py --db data/demo.sqlite3 demo
python3 alpine.py --db data/demo.sqlite3 ask "How did Ian store his notebook?"
```

For PDF import and the full test suite, install the PDF dependency in a virtual environment. PDF references retain one-based viewer position and embedded page label. PDFs need a readable text layer. Course reading links require the EPUB.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python evaluate.py
```

Use `ALPINE_DB` or the global `--db` flag to choose a database. Unit tests use original synthetic fixtures. The evaluation command requires a locally imported textbook. Labeled queries and expected locations are committed; textbook passages and images are not.

See the [architecture handoff](ALPINE-RAG-ARCHITECTURE-HANDOFF.md) and [engineering decisions and release backlog](docs/architecture/rag-strategy.md).
