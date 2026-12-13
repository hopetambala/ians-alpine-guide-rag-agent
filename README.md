# Ian’s Alpine Guide

Ian, start with a question like **“What should I practice with my accessory cord?”** The guide opens a short desk exercise and points you to the section of *Mountaineering: The Freedom of the Hills*, 10th edition, that goes with it. You can read the original text, look at the figures, and check what you remember.

The course currently has **three guided lessons**. The study desk searches **all 28 chapters**, the ratings appendix, and the glossary. Both run on your own computer.

[Open the guide](#open-the-guide) · [Walk through a lesson](#walk-through-a-lesson) · [Connect an agent](#connect-an-agent) · [Find your way around the code](#find-your-way-around-the-code)

## Open the guide

From the project folder, check whether the book is already loaded. You’ll need Python 3.10 or newer with SQLite FTS5. The EPUB study desk works with the Python standard library.

```sh
python3 alpine.py status
```

If you see `"format": "epub"` and the tenth-edition title, skip the import. On a fresh checkout, supply your own copy of the book and run this once. Replace the quoted path with the location of your EPUB file or unpacked EPUB folder.

```sh
python3 alpine.py ingest "/path/to/your/book.epub"
```

Start the website and leave the terminal open while you study. Press **Ctrl+C** when you’re finished. Next time, just run the same command.

```sh
python3 alpine.py serve
```

[Open Ian’s study desk on this computer](http://127.0.0.1:8741/)

## Walk through a lesson

Start with **Plan your learning**, or jump to **Get to know your practice cord** if you have the cord in front of you.

1. **Open the reading.** The cord lesson links to “Knots, Bends, and Hitches” in Chapter 8. The link takes you to that section with its figures and captions.
2. **Try the exercise.** Follow the prompt with loose cord on a table, or sketch the shapes on paper. Use **Discuss this reading** to ask the tutor about the terminology.
3. **Check your answer.** Suppose you miss the question about a *bight*. If you tick the save box, the next visit brings you back to that concept with the reading and a different question. A correct saved follow-up clears the review. Leave the box unchecked to get feedback for this attempt without updating your study record.

The third lesson, **Prepare for hands-on instruction**, helps you turn a study question into something an instructor can observe in class. Quiz results track knowledge checks. Qualified instructor review of the technical curriculum is still pending.

## Ask the study desk

| Try asking | What to expect |
|---|---|
| “What should I review next?” | A saved concept review takes priority over the next unfinished lesson. |
| “What is a bight?” | A glossary answer with a link to the entry in your copy. |
| “How do contours show elevation on a topographic map?” | Relevant passages you can open in context. Broad questions often return readings for you to compare. |
| “What is today’s avalanche forecast?” | A redirect to current official sources. Live weather and advisory feeds are on the roadmap. |

You can also ask questions from the terminal with `python3 alpine.py ask "What is a bight?"`. The textbook, search index, and saved study progress stay on your computer and are excluded from Git.

## Connect an agent

Start the website, then give an agent running on the same computer this instruction:

> Read http://127.0.0.1:8741/llms.txt. Help me study the recommended lesson. Link me to the book section you used, and ask before saving a quiz result or remembering a concept I missed.

An agent running in the cloud needs a separately configured connection to reach this local service. Any excerpts you send to that agent are shared with its provider. [Agent instructions](site/llms.txt) · [API reference](site/openapi.json)

## Find your way around the code

When Ian asks a question, the guide first checks whether he wants a lesson. For a textbook question, it searches the local index for relevant passages and attaches links back to the same version of the book. If the evidence is too thin, the guide can try a different search once. It can then return an answer, show the passages, or say it has insufficient evidence.

| If you want to… | Start here |
|---|---|
| Change a lesson, quiz, or rule for revisiting a missed concept | [Curriculum and learner memory](curriculum.py) |
| Change what Ian sees or how the quiz behaves | [Page layout](site/index.html) · [Website interactions](site/site.js) |
| Follow a question from the website or CLI to an answer | [Entry points and HTTP API](alpine.py) · [Tutor routing and answer checks](guide.py) |
| Understand how a citation gets from the book to the screen | [EPUB import](epub.py) · [Passage search](retrieval.py) · [Section reader](reader.py) |
| See the original design, decisions made so far, and remaining work | [Architecture handoff](ALPINE-RAG-ARCHITECTURE-HANDOFF.md) · [Decisions and roadmap](docs/architecture/rag-strategy.md) |

### Try it without the book

The demo includes two original notebook pages. Give it a separate database because importing a collection replaces the active index in the selected database.

```sh
python3 alpine.py --db data/demo.sqlite3 demo
python3 alpine.py --db data/demo.sqlite3 ask "How did Ian store his notebook?"
```

### Run the checks

The unit tests use small fixtures and cover the import, citations, quiz flow, and learner memory. Install the PDF dependency to run the full suite. It also enables import of searchable PDFs with page citations. The guided lessons use the EPUB for their reading links.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

With the EPUB indexed, run `python3 evaluate.py` to compare search modes on ten labeled questions and check five cases where the tutor should decline to answer. The default search uses SQLite BM25. Set `ALPINE_RETRIEVAL=hybrid` to try combined keyword and vector search, or `ALPINE_DB` to point the guide and evaluation at a different database.

For optional local text generation, start Ollama, run `ollama pull qwen2.5:3b`, then launch the guide with `ALPINE_MODEL=qwen2.5:3b python3 alpine.py serve`. If the model is unavailable or its EPUB answer fails citation checks, the guide falls back to the retrieved passages.
