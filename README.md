# Ian’s Alpine Guide

A private, local-first study companion for Ian and his own AI agent. Index a searchable PDF of *Mountaineering: The Freedom of the Hills*, 10th edition, then ask questions through the study desk, HTTP API, or CLI. The repository includes two original test pages. Supply the book separately.

## Try the study desk

Use Python 3.10+ with SQLite FTS5. From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python alpine.py demo
python alpine.py serve
```

Open [the study desk](http://127.0.0.1:8741). Click **Try a sample question**, then **Ask the guide**. The demo, server, and search work with the Python standard library alone. The dependency is for PDF extraction.

## Import the textbook

Use your own searchable, unlocked 10th-edition PDF. The operator identifies the edition. The importer cannot authenticate it. Scans need a text layer supplied by OCR. Diagrams are not interpreted. Store the original outside the checkout or inside the ignored data directory.

```sh
python alpine.py ingest "/path/to/your/book.pdf"
python alpine.py status
python alpine.py ask "What does the book say about belaying?"
```

Importing replaces the active collection, including any practice pages. A failed import rolls back. Review the page count and blank-page count (`skipped`) after import. Page citations use the one-based PDF viewer position. The API also returns the PDF's embedded label. Printed numbers may differ. For separate collections set `ALPINE_DB` or pass `--db path` **before** the command.

## Generate an answer locally

With no model configured, the service sends ranked source excerpts to Ian or his agent. Ian’s agent can synthesize those excerpts using the instructions in [the agent guide](site/llms.txt). For generation inside the study service, install [Ollama](https://ollama.com/download), start it locally, then run:

```sh
ollama pull qwen2.5:3b
ALPINE_MODEL=qwen2.5:3b python alpine.py serve
```

Stop an existing study server before restarting it with the model. You can also set the same environment variable on the CLI query. The model requires a separate download. Inference sends retrieved passages to the loopback Ollama service. An unavailable model or malformed citation response falls back to evidence-only mode.

## Connect Ian’s agent

On the computer running the service, give the agent this instruction:

> Read http://127.0.0.1:8741/llms.txt and the linked API schema. Use the study guide for questions about the textbook. Check the active collection, ask a focused question, and cite the PDF page for each supported claim. Tell me when the source is insufficient.

Agents with a shell can also run `python alpine.py ask "…"` directly. Hosted agents need a local tool bridge to reach the machine. Keep the service bound to loopback. A website alone does not grant a cloud agent access to the book.

```sh
curl -s http://127.0.0.1:8741/api/status
curl -s http://127.0.0.1:8741/api/ask -H 'Content-Type: application/json' \
  -d '{"question":"How did Ian store his notebook?"}'
```

## How retrieval works

Page-local chunks of up to 180 words with 30 words of overlap are stored in SQLite FTS5. Search uses lexical BM25 ranking, simple term normalization, a minimum overlap check, and up to three distinct source pages. The local model receives the selected passages and returns claims with source IDs. The server checks IDs against this query’s hits. Reference validation cannot establish that a claim is true. Review the cited page, especially when drawings or tables matter. Try the book’s own terminology for missed matches.

Source files, index, and private text stay out of version control. Queries and passages stay on the machine with local generation. If Ian connects a cloud-based agent, the excerpts it receives are subject to that agent’s data handling. Use the guide for study. Current weather, avalanche forecasts, and emergency decisions need other resources.

## Verify

```sh
python -m unittest discover -s tests -v
```

The suite covers retrieval, PDF extraction, replacement and rollback, model integration with a fixture response, and the HTTP agent contract. No model download is needed for the tests.
