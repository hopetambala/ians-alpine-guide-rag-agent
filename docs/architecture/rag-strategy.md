# How Ian’s guide implements the handoff

The gift has a shareable introduction and a private study desk. The same Python tutor serves the desk, CLI and MCP clients. It uses the kind of source that can answer Ian’s question. A textbook explains a term, a course provider sets its equipment policy, and a dated bulletin describes conditions within a defined area. [Original handoff](../../ALPINE-RAG-ARCHITECTURE-HANDOFF.md)

## Decisions in this release

| Decision | What it gives Ian | When to revisit |
| --- | --- | --- |
| Publish the gift introduction separately from the private service | The public gift can open in a browser. The local service holds the licensed copy Ian supplies, the index, reading links and notebook. | Hosting private study sessions requires rights to serve the material, authenticated access, separate learner records and a deployment budget. |
| Retain Python, SQLite FTS5 and a loopback HTTP server | Existing clients, PDF import and local generation share one service. The EPUB flow can run with the Python standard library. Optional MCP connects multiple chat clients. | Consider Next.js, PostgreSQL/pgvector and managed hosting when a multi-user deployment or measured performance requirement justifies migration. |
| Keep edition and section metadata in the index | Every EPUB citation leads to a revision-bound chapter section, glossary entry or figure context. Import replaces the active collection transactionally. The source registry distinguishes the book, project exercises, provider publications and external agency feeds. | Add a new publication when use rights, edition, intended application and conflicting guidance can be reviewed. |
| Route in application code and bound retrieval | A provider question returns attributed policy. A desk request uses the learner and curriculum tools. The tutor can reformulate a textbook search once. It can return passages or withhold unsupported claims. Field decisions, emergencies and equipment suitability have separate handling. | Compare a larger orchestrator or a new model against labeled cases for ambiguous questions and mixed intents before changing the routing. |
| Keep section-aware lexical retrieval as the default | SQLite BM25 supplies candidates. Chapter-based word distributions supply a local semantic comparison, and reciprocal rank fusion combines rankings in hybrid mode. Heading and neighborhood experiments run separately in the benchmark. | Use held-out paraphrases, citation checks, latency measurements and a justified cost budget to select a trained embedding, cross-encoder, graph search or speculative drafting. [Evaluation evidence](../../review/evidence.md) |
| Model course preparation as explicit relationships | Fifteen unique lessons share three pathways. The general path contains ten lessons, WTC thirteen, and IAG eleven. The relational tables connect prerequisite lessons, sections, concepts, study materials, course applicability and instructor follow-up. Saved missed concepts can take priority over a new lesson. | Compare a graph retriever against the existing benchmark before adding one to the tutor. Seek instructor assessment of the pathway and its learning objectives. |
| Keep personal records separate from evidence | The notebook stores a course goal, confirmed equipment and self-reported practice. Consent and a version check protect writes. Saved quiz results and concept reviews are tied to the active book revision. An inventory item records possession and a practice note records Ian’s account. | Multi-user access, synchronization and instructor-signed observations require identity, permissions and new tests for those workflows. |
| Request official conditions only for a supported point | The companion supplies point weather, NWS alerts, region-appropriate avalanche sources, scheduled highway work and land-manager access links. Each product carries location, publisher and a status. Time-bounded products include issue and validity information when available. | Expand coverage after verifying the geographic boundaries, product schema and expiry behavior of each new source. [Coverage and freshness rules](../live-sources.md) |

## What counts as evidence

The active publication supports textbook claims. Glossary answers and authored terminology comparisons are linked to retrieved text. For introductory topics the tutor gives the local model a question and paragraphs from the retrieved section. A draft must supply a short exact supporting quote. A second model call checks the explanation for relevance, unsupported additions and missing qualifications. The application withholds a rejected draft. Other book topics retain the complete-sentence check on model output. The same model performs both calls, so correlated errors remain possible. Tables remain available in the section reader and are excluded from text-only generation.

The providers are the authorities for admission, course content and gear rules. Their pages are linked and the registry records review dates. WTC’s textbook page and FAQ name different editions. The course path surfaces the discrepancy and directs Ian to the current handbook and WTC staff. The guide has no manufacturer-manual collection for exact product decisions. [Source definitions](../../sources.py) · [Provider records](../../course_paths.py)

MCP tools return the same structured results as the local application. A chat client can synthesize those results in its own words. Its response quality needs a client-specific test. The app binds locally, and shared chat credentials or a shared tunnel would give the connected audience access to the single learner’s study record. [Client setup](../../setup.md)

## Evaluation and release gates

| Area | Repeatable check | Acceptance or dependency |
| --- | --- | --- |
| Gift and book study | Open and skip the gift, replay it, read a private section, open a cited answer and try a knowledge check. Use the full unit suite and the SDK integration test. | Public assets contain no book passages or personal records. Reading links resolve to the exact active revision. |
| Course behavior | Run the independent reviewer against a temporary copy of the indexed book. Compare course policy answers to provider publications and inspect mixed field/study prompts. | A qualified instructor still needs to review the lesson objectives, readings, feedback and high-risk cases. Record the reviewer, edition, date, findings and corrections. [AI review](../../review/course-preparation.md) |
| Retrieval quality | Run the labeled edition benchmark and the raw FTS, lexical, hybrid and heading/neighborhood comparisons. Audit claim support and abstentions separately. | Starter queries are development cases. Broader claims about retrieval quality require independent labels, unseen questions and relevance judgments. [Benchmark and results](../../review/evidence.md) |
| Adaptive learning | Exercise saved and unsaved checks, alternate questions, prerequisites, empty inventories, corrections, removals and stale submissions. | Suggestions use confirmed data. Old submissions cannot overwrite a newer notebook or assessment state. |
| Current sources | Test point matching, zone boundaries, future and expired products, missing feeds, canceled work and broken transport. Manually compare a briefing to the publisher before relying on a changing endpoint. | Failed or expired products keep their official links and withhold current content. Route and field decisions remain with the instructor or local leader. |

From the project root, run the commands in the [README](../../README.md). Set `ALPINE_RETRIEVAL` to `lexical`, `semantic` or `hybrid` to select a retrieval variant. Set `ALPINE_TRACE=1` for local request diagnostics on standard error. The trace contains the route, outcome, revision, attempt count, source identifiers, claim count and elapsed time. It omits the question, excerpts and notebook contents. The default retrieval path makes no paid model call. Client-side token usage and cost are outside this service.


## Teaching workflow and remaining work

The desk and MCP adapter share the same teaching turn. Starting a lesson reads the recommended curriculum unit and its revision-bound book section. The response includes the lesson activity and active check. A follow-up uses a reading and topic carried by that client. The server reloads evidence from the current edition. An ordinary new question starts a new lookup. A first search with no hits can use the local model to rephrase the question once within the two-search budget. A rewritten search must produce a verified explanation before its evidence is shown.

| Phase | Delivered | Remaining acceptance work |
| --- | --- | --- |
| Book study | The local Mac model and Ollama adapter support cited explanations. The desk brings the reading, illustration, exercise and check into one exchange. | Observe Ian starting from the gift on his study computer. Have a qualified instructor review the technical curriculum and handoffs. |
| Adaptive teaching | General, WTC and IAG paths use saved progress, missed concepts and prerequisites. The tutor can select a reading and continue with a simpler explanation or example. | Test unseen questions and multi-turn explanations with beginner readers. Independently label citation support, omissions and example quality. |
| Connected knowledge | The prerequisite and equipment relationships support the study paths. | Evaluate trained retrieval and graph methods against independent labels before changing the default. Exact-model manufacturer manuals need approved sources before import. |
| Field preparation | The companion exposes the existing official, area-scoped briefing tools. | Confirm coverage, freshness and access with each issuer before expanding beyond the supported areas. |

The Python and SQLite application keeps the EPUB on the study computer. On-device generation adds no hosted service or model account. Additional deployment targets require a decision about book rights, model access and learner privacy.

### Implementation and verification

| Responsibility | Files changed for teaching sessions |
| --- | --- |
| Lookup, local generation and evidence checks | `retrieval.py`, `guide.py`, `teaching.py`, `local_model.swift` |
| Lesson selection and pathway | `curriculum.py`, `course_paths.py` |
| HTTP, MCP and client contract | `alpine.py`, `alpine_mcp.py`, `site/openapi.json`, `site/llms.txt` |
| Study desk | `site/index.html`, `site/site.js` |
| Regression checks and live scenarios | `tests/test_course_paths.py`, `tests/test_course_safety.py`, `tests/test_epub.py`, `tests/test_teaching.py`, `review/study_eval.py` |
| Usage and evidence | `README.md`, `review/evidence.md`, `docs/architecture/rag-strategy.md` |

Run the following from the project root. The model-enabled scenario uses a temporary copy of the book database. The Apple model requires a compatible study Mac.

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python evaluate.py
.venv/bin/python -m review.study_eval
.venv/bin/python -m review.study_eval --demo
.venv/bin/python -m review.study_eval --model apple-local
```
