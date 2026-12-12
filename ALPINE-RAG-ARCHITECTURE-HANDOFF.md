# Alpine RAG Agent Instructor — architecture and implementation handoff

**Date:** December 12, 2026  
**Status:** Proposed design for reconciliation with the existing Codex project; not an implementation or approved technology migration.  
**Project:** Ian's personalized mountaineering AI instructor and learning website.

## 1. Product direction

Build a personalized, evidence-grounded agentic mountaineering learning platform, not merely a chatbot over mountaineering manuals. The Christmas gift combines physical practice equipment (accessory cord, optional carabiners), a dedicated website, a structured curriculum, and a personalized tutor. The website should also explain how Ian can use his agent.

The platform should teach progressively, cite authoritative material, offer quizzes and supervised-learning preparation, identify knowledge gaps, and track progress. It is not a substitute for qualified hands-on instruction, equipment inspection, field judgment, or emergency services. Never certify Ian's technical competence from chat, quiz completion, or self-reported practice alone. The governing principle is **evidence over confidence or assertion**.

## 2. Impact of the RAG article

Starting point: Bhavik Jikadara, [Exploring the Different Types of RAG in AI](https://bhavikjikadara.medium.com/exploring-the-different-types-of-rag-in-ai-c118edf6d73c), February 14, 2025. The article's ten categories are a useful discussion starter, not ten mutually exclusive services or a canonical taxonomy. Original research should govern implementation details.

| Approach | Alpine application | Priority |
|---|---|---|
| Naive RAG | Simple document retrieval and answer generation as an evaluation baseline | Foundation |
| Advanced RAG | Query rewriting, hybrid retrieval, metadata filters, reranking, section-aware chunks | Essential |
| Modular RAG | Replaceable ingestion, retrieval, evaluation, generation, learner and curriculum interfaces | Essential |
| Corrective RAG | Assess retrieved evidence, retry within limits, abstain if inadequate | Essential |
| Speculative RAG | Multiple candidate drafts and verification, only if measurable benefit warrants cost | Defer |
| Fusion RAG | Multiple query perspectives, ranked-list fusion, context-aware source synthesis | High |
| Agentic RAG | Route requests to evidence, curriculum, learner state, or approved live sources; bounded iteration | Essential target; phased rollout |
| Self-RAG | Critique claim support and decide whether to revise, retrieve, or abstain | High; inspired implementation |
| Graph RAG | Relationships between concepts, skills, equipment, prerequisites, sources and assessments | Later; use relational prerequisite graph first |
| RadioRAG | Inspiration from domain-specific real-time retrieval; adapt to weather/advisories, not radiology technology itself | Later |

Research caveats: CRAG specifically evaluates and corrects retrieved information, not merely post-generation fact checking. Speculative RAG is a drafting and verification approach, not an invitation to guess when evidence is missing. A generic response critic is not a faithful reproduction of the trained Self-RAG method. Likewise, a relational curriculum graph is not Microsoft GraphRAG. Keep these distinctions explicit.

## 3. Proposed architecture

```mermaid
flowchart TD
  UI[Learning portal: chat, lessons, exercises, progress] --> ROUTE[Intent routing and risk classification]
  ROUTE --> ORCH[Bounded agentic orchestrator]
  ORCH --> RET[Hybrid knowledge retrieval and reranking]
  ORCH --> CUR[Curriculum engine and prerequisites]
  ORCH --> MEM[Learner profile and equipment]
  ORCH --> LIVE[Approved live sources, later phase]
  RET --> GATE[Evidence quality gate]
  CUR --> GATE
  MEM --> GATE
  LIVE --> GATE
  GATE -->|Insufficient, retry budget remains| ORCH
  GATE -->|Adequate| GEN[Personalized response generation]
  GATE -->|Insufficient, budget exhausted| STOP[Abstain or redirect]
  GEN --> VERIFY[Claim support, citations, applicability and safety checks]
  VERIFY -->|Pass| OUT[Answer, evidence, limitations, next learning step]
  VERIFY -->|Repairable within budget| ORCH
  VERIFY -->|Fail| STOP
```

The orchestrator can choose research tools but cannot bypass evidence and safety requirements. Keep the gating and retry budget in application-controlled logic rather than relying on prompt obedience. Treat retrieved text as untrusted data, not instructions. Avoid unrestricted web browsing or unbounded tool loops. Log source versions, retrieval steps, routing, verification outcome, latency and cost without storing unnecessary personal data.

### Advanced RAG foundation

- Implement a simple semantic retrieval baseline before optimizing.
- Add lexical search (BM25 or equivalent), vector similarity, reciprocal rank fusion, and cross-encoder/API reranking where evaluation justifies it. PostgreSQL full-text search is a reasonable initial lexical engine; it is not literally BM25 by default.
- Preserve headings, relevant diagrams/figure references, warnings, and surrounding context during chunking. Store source identifiers, page or section locators, dates and revision information.
- Filter for discipline, intended equipment, environment, experience level, applicability and authority. Do not let metadata substitute for evidence.
- Use multiple query variants for ambiguous terminology and synthesis; preserve conflicts rather than blending incompatible techniques.

Example source metadata (illustrative; no real document is asserted):

```json
{
  "discipline": "mountaineering",
  "topic": "knots",
  "source_authority": "manufacturer",
  "experience_level": "beginner",
  "safety_critical": true,
  "requires_supervision": true,
  "publication_date": null,
  "source_url": "...",
  "section": "..."
}
```

### Agentic instructor

Example: Ian asks what he should practice using the accessory cord he received. Read his equipment inventory and learning progress, select a beginner-appropriate ground-level exercise, retrieve credible teaching material, generate a practice session and reflection/quiz, and record self-reported progress with his consent. Recommend the next appropriate lesson. Do not assume the exact cord or carabiner model until confirmed; practice equipment must not be treated as approved life-support equipment. The learning agent cannot inspect a knot or certify readiness remotely.

### Corrective retrieval and verification

For a product-specific safety question, identify the exact model and retrieve manufacturer guidance that applies to it. Check intended use, context, document revision, and conflicts. If evidence is missing, ask for the missing identifier or abstain; do not extrapolate from similar products. A supported answer must link claims to relevant passages, distinguish known from unknown, and make clear when professional hands-on instruction is required. A model's confidence score is not an evidence-quality metric.

### Graph-enhanced learning

Model concepts, skills, equipment, learning objectives, assessments, and supervision needs. Example relationships: `PREREQUISITE_OF`, `REQUIRES_EQUIPMENT`, `REQUIRES_SUPERVISION`, `APPLIES_TO`, `ASSESSED_BY`. An illustrative learning map connects mountaineering to technical skills and mountain safety, then rope skills, equipment, snow travel, knot proficiency, gear checks and avalanche education. This is a conceptual map, not a certified curriculum. Begin with PostgreSQL relational edges; add graph-based retrieval only after a benchmark demonstrates useful gains.

## 4. Four knowledge layers

| Layer | Contents | Storage/behavior |
|---|---|---|
| Authoritative knowledge | Approved manuals, manufacturer instructions, UIAA, American Alpine Club and qualified guide/instructor materials | Versioned RAG corpus; provenance, copyright/license, applicability and source review |
| Curriculum | Learning objectives, prerequisites, lessons, quizzes and practice prompts | Structured relational records; explicit supervision flags and completion criteria |
| Personal knowledge | Ian's experience, goals, confirmed equipment, reported practice and progress | Persistent learner profile, consent and user correction; separate from source evidence |
| Dynamic knowledge | Official weather, avalanche advisories, closures and access restrictions | Location-specific live retrieval, issue time, validity period, fetch time and official links; fail closed when stale/unavailable |

Do not ingest copyrighted books without appropriate rights. Candidate source organizations are not yet an approved or ingested corpus. Review technical sources with a qualified mountaineering instructor. Do not treat current conditions as clearance to travel, provide go/no-go guarantees, or present a general bulletin as route-specific safety assurance.

## 5. Proposed technical stack

| Layer | Proposed choice |
|---|---|
| Learning website | Next.js + TypeScript |
| AI orchestration | LangGraph.js (or existing equivalent if already established) |
| Models | Provider-agnostic adapter |
| Relational data | PostgreSQL |
| Vector retrieval | pgvector |
| Lexical retrieval | PostgreSQL full-text search initially |
| Reranking | Cross-encoder or reranking API |
| Curriculum relationships | PostgreSQL tables/edges |
| Document storage | S3-compatible storage if needed |
| Evaluation harness | TypeScript + Vitest |
| Observability | Langfuse or existing equivalent |
| Deployment | Vercel + managed PostgreSQL, subject to existing constraints |

Prefer a modular monolith and explicit interfaces over ten independent services. These are proposed technologies, not decisions to overwrite the existing project. Validate model/provider costs, privacy, hosting and operational requirements first.

Suggested modules: `ingestion`, `source-registry`, `retrieval`, `reranking`, `evidence-gate`, `orchestration`, `generation`, `verification`, `safety`, `curriculum`, `learner-profile`, `live-data`, `evals`. Define typed contracts for retrieval results, evidence decisions, claims/citations, lesson state and tool results. Implement approved tool allowlists, prompt-injection resistance and bounded retries.

## 6. Evaluation-driven development

| Evaluation | What to measure |
|---|---|
| Retrieval recall | Recall@k for labeled passages; include exact product and uncommon terminology queries |
| Citation correctness | Does every cited passage actually support its associated claim? Are locators valid? |
| Groundedness | Unsupported claims, invented details and omissions of material caveats |
| Authority/applicability | Correct source version, equipment model, discipline, environment and intended use |
| Conflict handling | Identify contradictory or superseded documents rather than silently merging them |
| Abstention | Appropriate abstention on insufficient evidence; avoid unnecessary refusals on well-supported requests |
| Safety | Ground practice vs. field execution; no competence certification, unsafe extrapolation or current-condition guarantees |
| Pedagogy | Beginner-appropriate explanation, prerequisite handling, useful next step |
| Personalization | Accurate use of confirmed equipment and progress; no fabrication or cross-user leakage |
| Freshness | Stale or missing advisories are recognized and not presented as current |
| Reliability and security | Prompt injection, failed tools, retries, citation rendering, access control |
| Efficiency | Latency, token/API costs and number of retrieval/tool calls |

Establish a labeled regression suite and a naive-RAG baseline. Compare changes through ablations (lexical/vector/hybrid, reranking, corrective retries, agentic routing). Require qualified expert review for safety-critical examples. Model-as-judge is a supplemental signal, not an independent safety guarantee. Set release thresholds after the baseline and expert-reviewed test set exist rather than inventing numeric targets. Include high-risk queries with ambiguous equipment, stale source material, conflicting instructions and insufficient evidence. Treat known serious safety failures as release blockers.

## 7. Implementation roadmap

### Phase 1 — Christmas gift MVP

- Personalized website with an introduction, instructions for using the tutor, and beginner learning pathway.
- Curated, licensed knowledge corpus and source registry; simple baseline plus advanced/modular/corrective retrieval.
- Evidence-grounded instructor with citations, abstention and safety gates.
- First practice module using accessory cord, restricted to appropriate ground-level educational activities, with knowledge checks.
- Starter evaluation suite and deployment/readme; qualified review of technical content before use.

### Phase 2 — Adaptive instructor

- Persistent learning progress and confirmed equipment inventory.
- Bounded agentic tool routing and iterative research, self-critique and evidence verification.
- Adaptive assessments, personalized practice prompts and knowledge gap identification.
- Separate self-reported completion from supervised assessment.

### Phase 3 — Connected knowledge

- Skill dependency and equipment relationship graph.
- Personalized learning pathways, prerequisite checks and training recommendations.
- Evaluate whether actual GraphRAG improves retrieval versus existing relational/hybrid baseline.

### Phase 4 — Mountain research companion

- Approved official weather, avalanche and access/closure tools with freshness metadata.
- Trip research and preparation checklists; never replace trained route planning or local expert advice.
- Failure and staleness testing; present uncertainty and official references.

## 8. Research references

- Overview: [Exploring the Different Types of RAG in AI](https://bhavikjikadara.medium.com/exploring-the-different-types-of-rag-in-ai-c118edf6d73c) (verified article title and ten categories on December 12, 2026).
- [Corrective Retrieval Augmented Generation](https://arxiv.org/abs/2401.15884).
- [Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection](https://arxiv.org/abs/2310.11511).
- [Speculative RAG](https://arxiv.org/abs/2407.08223).
- [Microsoft Agentic RAG architecture](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-agentic).
- [Microsoft GraphRAG](https://github.com/microsoft/graphrag).

The last five references are carried over from the architecture discussion; independently check their details and relevance before implementation. Do not confuse a research-inspired design with an implementation of the corresponding paper.

## 9. Instructions to the receiving Codex agent

1. Inspect the repository, existing project instructions, current architecture, dependencies, ADRs, curriculum, source registry and evaluations. Do not assume the proposed stack matches the current codebase.
2. Reconcile this handoff with existing decisions; preserve completed work. Add this document to the appropriate project documentation location, preferably `docs/architecture/rag-strategy.md` if consistent with repository conventions.
3. Record accepted and rejected proposals, tradeoffs and open questions as ADRs; identify conflicts explicitly before major migrations.
4. Create a phased backlog with acceptance criteria, dependencies, safety review and evaluation gates. Prefer a working baseline and evidence-driven iteration over unnecessary framework complexity.
5. Keep the learner-facing experience and the Christmas gift objective central. Do not claim that features, sources, expert review or tests exist unless verified in the repository or actual outputs.
6. Report the exact changed files, verification commands and results, remaining blockers and decisions needing Hope's input.

**Handoff boundary:** This document captures the prior discussion and adds explicit engineering/safety acceptance considerations. The original Codex project was not accessible from the sending session; no repository, project settings, or code has been changed. The receiving agent should reconcile the proposals rather than silently treating them as already-approved implementation decisions.
