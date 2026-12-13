# Ian’s Alpine Guide

Ian, scan the QR on the **printed gift card from Hope**, unwrap the gift and tap **Download your book**. Hope bought the EPUB for you. You can download it without an email address or GitHub account. If you scan on your phone, transfer the downloaded EPUB to the computer where you want to study.

Now open **Claude, Codex, ChatGPT or Cursor** and paste the message below. When your agent asks where the book is, give it the path to the file on your computer. Keep the printed QR and its private link to yourself.

[Preview the gift website](https://hopetambala.github.io/ians-alpine-guide-rag-agent/) · [Preview the public card design](gift/ians-alpine-gift-card.pdf) · [Read the independent course review](review/course-preparation.md)

## Give this message to your agent

```text
Help me set up Ian’s Alpine Guide from https://github.com/hopetambala/ians-alpine-guide-rag-agent. Read https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md and follow the instructions for this chat app. Hope bought me Mountaineering: The Freedom of the Hills, 10th edition. I can download the EPUB from my printed gift card. Ask me for its local file path when you need it. Once connected, call guide_status, show me the first lesson and link its reading. Ask before saving anything about me.
```

A local coding agent with terminal access can run the setup on the computer holding your book. A hosted ChatGPT conversation can walk you through it. To call the private tutor from ChatGPT on the web, your workspace needs a custom MCP connection and a secure tunnel to that computer. [Instructions for your chat app](setup.md)

The book behind the gift is **Mountaineering: The Freedom of the Hills, 10th edition**, a standard introductory reference for mountaineering. The tutor searches the chapters and glossary in your own EPUB and links to sections where you can see the figures in context. Your private desk also has **15 lessons** and a notebook for questions to bring to class. [See the edition at Mountaineers Books](https://www.mountaineers.org/books/books/mountaineering-the-freedom-of-the-hills-10th-edition)

## Open your study desk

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

Start the desk, leave the terminal open, and follow the link underneath. On your next visit, this is the only command you need. Press **Ctrl+C** in the terminal to close the desk.

```sh
python3 alpine.py serve
```

[Open my local study desk](http://127.0.0.1:8741/)

## Spend your first eight minutes here

1. Choose **Unwrap your gift**, then **Try the cord lesson**. You can also skip the animation or replay it later.
2. In **Get to know your practice cord**, open the Chapter 8 reading. Put a loose cord on the table or sketch it. Read the exercise, look at the figure and try the check. **Discuss this reading** lets you ask about what you see.
3. Decide what you want the guide to remember. Saving a missed concept brings it back with a different question. An unsaved answer still gives you feedback.
4. Open **Companion** and choose a course goal. Add the gear you actually own, or leave the inventory empty. You can change your goal, correct an item, or add a note after a desk exercise, class or outing.

## Choose what to study next

| If you want to… | Try this |
| --- | --- |
| Understand something in the book | Ask “What is a bight?” and follow the citation. The desk searches all 28 chapters, the ratings appendix and the glossary. Broad questions can return passages for you to compare. |
| Prepare for the Wilderness Travel Course | Choose WTC in **Prepare for class** to see its 13 lessons. Start with contour lines, map and compass vocabulary, packing, or camp planning. The pathway includes provider guidance on gear, conditioning and assigned reading. [Official WTC course](https://wildernesstravelcourse.org/the-course/) |
| Prepare for International Alpine Guides | Choose the 11-lesson IAG path to map your off-trail experience, study the terminology and write questions for your guide. Check the provider’s entry and fitness requirements directly. [Official IAG course](https://www.internationalalpineguides.com/intro-mountaineering) |
| Decide what to do with the gear on your desk | Save confirmed items in **Companion**, then read **Next desk exercise**. A practice entry records your own account. A qualified instructor can assess physical technique in person. |
| Learn to read a current bulletin | Open **Official conditions** in the companion and choose **Mosquito Flat** or **Hidden Valley**. Read the issuer, area and expiry. Recheck the exact route and outing date with your instructor. [Coverage and source guide](docs/live-sources.md) |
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

To run the checks, install the optional PDF and MCP dependencies in a virtual environment. The last three commands use a locally indexed tenth-edition EPUB. The review probe works on a temporary copy and leaves the study record alone.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-mcp.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python evaluate.py
.venv/bin/python -m review.compare_sections
.venv/bin/python review/probe.py
```

The CLI also supports `sources`, `areas`, `advisories mosquito-flat`, `practice` and `course-paths --goal wtc`. To select another database for both the server and the chat adapter, set `ALPINE_DB` to its absolute path. For optional local generation, start Ollama, install a model such as `qwen2.5:3b`, and set `ALPINE_MODEL` to its installed name. If generation fails the evidence checks, the guide returns the retrieved passages.
