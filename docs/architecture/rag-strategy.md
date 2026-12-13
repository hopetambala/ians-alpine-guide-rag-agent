# Engineering decisions for the Christmas instructor

The [architecture handoff](../../ALPINE-RAG-ARCHITECTURE-HANDOFF.md) governs product scope, evidence requirements, and release decisions. This implementation covers the private Christmas study desk and the first consent-based progress feature.

| Decision | Basis | Revisit when |
|---|---|---|
| Keep Python, SQLite FTS5, and the loopback website | The existing CLI, PDF importer, local model adapter, API and study desk work together. The supplied book is private. | A licensed hosted corpus, access controls, operating budget, and remote access requirement exist. Evaluate Next.js, PostgreSQL/pgvector and deployment together. |
| Import EPUB structure directly | An EPUB heading, glossary entry or figure can be located without guessing a printed page. Edition metadata, revision and source coordinates travel with the evidence. | A second edition or source needs a registry entry and explicit applicability rules. |
| Start with section-aware lexical ranking | On this edition, lexical and fused ranking each returned the labeled section for 10 of 10 starter queries. The local distributional baseline returned 2 of 10. | A held-out set of Ian's questions demonstrates a gain from fusion, a trained embedding model or a reranker. |
| Route in application code | A study request selects a lesson, an evidence query searches the source, and recognized field decisions redirect. Retrieval gets at most one reformulation. | Additional tools need routing. Compare the bounded implementation with a LangGraph workflow before migrating. |
| Keep learner state and source evidence separate | Quiz choices are checked locally. Opt-in completions are keyed by lesson and corpus revision. Opt-in missed concepts select an alternate check for the next session. The database keeps the pending question and a version for stale-submission checks. It does not store the selected answer. The curriculum is original editorial material. | A learner asks for editable inventory, practice history or cross-device progress. |
| Prefer evidence-only output when support is unclear | Glossary answers and the authored terminology comparison are checked against the retrieved source. Optional EPUB model claims must be short, occur in a cited passage, and reference valid hits. | An expert-reviewed set supports richer paraphrase verification. String inclusion alone cannot establish contextual applicability. |

## Retrieval and evaluation

The lexical baseline uses SQLite BM25. The lightweight semantic baseline represents each word by its distribution across the book's chapters and projects passages and queries into that space. Hybrid retrieval combines ranked lists with reciprocal rank fusion. All three variants share the same section-aware scoring and evidence gate in the evaluation. This design measures candidate selection and requires no external model or book upload. The starter labels favor exact terms; the ten examples are development cases and offer limited evidence about paraphrases.

The source registry currently holds one active publication. Chapters, glossary entries and the ratings appendix supply learning evidence. The reader renders private text, JPEG figures, captions and tables. Tables remain in their reading context and are excluded from text-only generation. An import replaces the active collection transactionally. Learner records remain separate. The service logs HTTP routes by default and omits question bodies and passages.

## Release gates and backlog

| Milestone | Dependency | Acceptance |
|---|---|---|
| Gift content review | Qualified mountaineering instructor and access to the source | Review each original lesson, its reading, feedback and field-decision redirects. Record reviewer, revision, date and unresolved issues before instructional release. Review is pending. |
| Broader retrieval and safety evaluation | De-identified learner questions and expert relevance labels | Measure recall, citation support, unnecessary abstentions and dangerous misses on unseen prompts. Include mixed intent, equipment ambiguity, missing caveats and conflicting editions before adding sources. |
| Adaptive instruction | Consent and an editable learner profile | Confirm equipment explicitly, support corrections and keep self-reported practice separate from instructor observations. |
| Connected curriculum | Multiple reviewed pathways | Store prerequisites and compare recommendation quality with the current ordered pathway before adding graph retrieval. |
| Current conditions | Approved official sources, licensing and time/location metadata | Verify validity periods and staleness handling. Fail closed for unavailable feeds. Keep trip decisions with Ian and his qualified local resources. |
