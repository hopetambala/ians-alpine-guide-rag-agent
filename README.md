# Ian’s Alpine Guide

To download your copy of **Freedom of the Hills**, scan the QR code on Hope’s printed card, unwrap the gift, and tap **Download your book**. The download is already paid for and opens without signing in. If you use your phone, send the EPUB to the computer where you’ll study.

To read with the tutor, paste the message below into **Claude, Codex, ChatGPT or Cursor**. If your app asks where the book is, give it the local file path. Keep your card’s private link to yourself.

[Preview the gift website](https://hopetambala.github.io/ians-alpine-guide-rag-agent/) · [Preview the public card design](gift/ians-alpine-gift-card.pdf) · [Read the independent course review](review/course-preparation.md)

## Give this message to your agent

```text
Help me set up Ian’s Alpine Guide in this chat. The instructions are at https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md and the project is at https://github.com/hopetambala/ians-alpine-guide-rag-agent. Check whether my book is already loaded. If you need the EPUB, ask where I saved it. Once connected, call guide_status to check the edition. Use ask_guide to answer “What is a bight?” Show me the answer in this chat with the reading link. Start the local reader if needed for citations and figures. Ask before saving anything about me.
```

A local coding agent with terminal access can run the setup on the computer holding your book. A hosted ChatGPT conversation can walk you through it. To call the private tutor from ChatGPT on the web, your workspace needs a custom MCP connection and a secure tunnel to that computer. [Instructions for your chat app](setup.md)

The guide is a retrieval-augmented generation (RAG) agent built for **Mountaineering: The Freedom of the Hills, 10th edition**. Ask about a contour interval and the agent finds the book’s explanation and links to the map in chapter 5. Ask about course gear and it cites the course provider. Its 15 lessons connect the readings to practice, and you can save a quiz result to pick up where you left off. [See the edition at Mountaineers Books](https://www.mountaineers.org/books/books/mountaineering-the-freedom-of-the-hills-10th-edition)

## Local reader setup for your agent

You need Python 3.10 or newer with SQLite FTS5. If you already have the project, open a terminal in its folder. To download it on a new computer, run these commands.

```sh
git clone https://github.com/hopetambala/ians-alpine-guide-rag-agent.git
cd ians-alpine-guide-rag-agent
```

Check which book is loaded.

```sh
python3 alpine.py status
```

If the status shows the tenth edition and `"format": "epub"`, it’s ready. For a first import, save the gifted EPUB in Downloads as `Freedom-of-the-Hills-10th-Edition.epub` and run the command below. If you keep a different name or location, use its actual path. Importing replaces the active collection in the selected database.

```sh
python3 alpine.py ingest "$HOME/Downloads/Freedom-of-the-Hills-10th-Edition.epub"
```

The agent can start the local reader to serve the citations it shares in chat. Leave the process running while reading. Press **Ctrl+C** in its terminal to stop it.

```sh
python3 alpine.py serve
```

On that computer, open the [study desk](http://127.0.0.1:8741/#desk) to ask a question or go straight to [Plan your learning](http://127.0.0.1:8741/#lesson-first-steps). The local homepage also has **Lessons** and **Study desk** links. You can bookmark an individual lesson. The public gift preview keeps these controls private.

## Start learning with the book

In your connected chat, say “Use Ian’s Alpine Guide to teach me mountaineering.” Ian starts with a reading, an activity and a knowledge check. His general path covers ten lessons, including map reading, compass vocabulary, packing, camp planning and preparing questions for supervised practice. A saved missed concept comes up for review. Grading works with the save box clear.

For a map lesson, ask “Why do closely spaced contour lines indicate a steeper slope?” Open the figure in chapter 5, then ask “Can you give me an example?” Keep the follow-up in that same chat.

## Ask your first question

In your connected chat, ask about something you want to understand. For example, “What is a contour interval? Show me the figure in the book.” Ask the agent to explain the figure in chat, link the source, and wait for your next question.

## Choose what to study next

| If you want to… | Try this |
| --- | --- |
| Understand something in the book | Ask “What is a bight?” and follow the citation. The desk searches all 28 chapters, the ratings appendix and the glossary. Broad questions can return passages for you to compare. |
| Prepare for the Wilderness Travel Course | “Use Ian’s Alpine Guide to show me the WTC study path and cite the course’s gear requirements.” |
| Prepare for International Alpine Guides | “Use the IAG path to suggest my next reading. Link the provider’s entry requirements.” |
| Practice with gear | “Find a desk exercise for my practice cord. Show me what you’d record in my notebook and wait for my permission.” |
| Learn to read a bulletin | “List the supported areas and wait for me to choose. Then show me the official sources, dates and coverage for that area.” |
| Use Claude, Codex, ChatGPT or Cursor | Connect your preferred app to the same tutor, book and saved progress. [Choose your app in setup.md](setup.md) |

A separate AI reviewer checked how the tutor handles course questions and field decisions. Qualified instructor review of the technical curriculum is pending. The course providers determine eligibility and make their own field assessments. [Course preparation review](review/course-preparation.md) · [Retrieval evidence](review/evidence.md)

## Where your information goes

The original EPUB, the private QR card, the decryption key, your search index and notebook stay out of the Git repository. The website serves an encrypted copy. The printed QR supplies the information your browser needs to unlock it. The study desk runs on the loopback address. A connected chat app receives the passages or notebook details its tools return. An official-conditions lookup contacts the publishers for the example area you selected. You can use the local desk and read the book without an AI account.

## Print Ian’s card

Hope can print `data/gift-card/Ian-Christmas-Gift-Card.pdf` from the computer where the gift was prepared. Choose **4 × 6 inches** and **actual size**. The same folder contains `Ian-Christmas-Gift-Card.png` at 300 DPI. The card linked near the top of this page is a public design preview. The private card in `data/gift-card/` unlocks Ian’s book.

To reproduce the private card on the preparation computer, use the purchased EPUB at `data/for-ian/Freedom-of-the-Hills-10th-Edition.epub`. Run these commands from the project folder using the existing gift key. The scripts read the key from its local file, so you can print the card without copying a secret into a command or a chat.

```sh
.venv/bin/python -m pip install cryptography Pillow reportlab pypdfium2
.venv/bin/python gift/package_book.py
.venv/bin/python gift/make_card.py https://hopetambala.github.io/ians-alpine-guide-rag-agent/ --key-file data/gift-book.key
```

## For someone maintaining the gift

| What you need | Where to look |
| --- | --- |
| Website, CLI and chat tools | [Website](site/index.html) · [Local server and commands](alpine.py) · [MCP adapter](alpine_mcp.py) · [HTTP schema](site/openapi.json) |
| Book import, citation links and tutor decisions | [EPUB importer](epub.py) · [Retrieval](retrieval.py) · [Tutor](guide.py) · [Source registry](sources.py) |
| Lessons, course paths and the notebook | [Knowledge checks](curriculum.py) · [Course facts and prerequisites](course_paths.py) · [Learner records](learner.py) |
| Review and engineering choices | [Reviewer instructions](.claude/agents/mountaineer-reviewer.md) · [Architecture handoff](ALPINE-RAG-ARCHITECTURE-HANDOFF.md) · [Decisions and review gates](docs/architecture/rag-strategy.md) |

To exercise the tutor without the book, import the two original demo pages into a separate database.

```sh
python3 alpine.py --db data/demo.sqlite3 demo
python3 alpine.py --db data/demo.sqlite3 ask "How did Ian store his notebook?"
```

To run all checks, install the test dependencies and Chromium in a virtual environment. The browser check uses synthetic readings and a temporary notebook. The last four commands use a locally indexed tenth-edition EPUB. The study scenarios and review probe work on temporary copies.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-mcp.txt cryptography playwright
.venv/bin/python -m playwright install --only-shell chromium
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m review.study_eval --demo
.venv/bin/python -m review.study_eval
.venv/bin/python evaluate.py
.venv/bin/python -m review.compare_sections
.venv/bin/python review/probe.py
```

The CLI also supports `sources`, `areas`, `advisories mosquito-flat`, `practice` and `course-paths --goal wtc`. To select another database for both the server and the chat adapter, set `ALPINE_DB` to its absolute path. On a Mac with Apple Intelligence available and a Swift toolchain that supports Foundation Models, the desk automatically uses the on-device model. For Ollama, start its local service, install a chat model and set `ALPINE_MODEL` to its installed name before starting the desk or MCP server. Set `ALPINE_MODEL=""` to use authored exercises, definitions and cited passages alone. A failed model check sends Ian back to the reading.
