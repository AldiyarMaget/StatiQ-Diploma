# ADR-03: Hybrid Sparse-Dense RRF Retrieval with In-Process LocalIntentRouter

| Field | Value |
|---|---|
| **ID** | `ADR-03` |
| **Status** | Accepted (Implemented in PoC) |
| **Date** | 2026-12-21 (Week 4, PA2 Baseline) |
| **Decision Owner** | Aldiyar Khassenov |
| **Linked Requirements** | `FR-03` (Pre-Retrieval Intent Routing), `FR-04` (Hybrid RRF Retrieval), `NFR-01` (Pre-Generation Latency ≤ 95 ms) |
| **Quality Attributes** | Retrieval Precision (MRR, Recall@K), Determinism, Low Latency, Cost Efficiency |

---

## Context

Enterprise knowledge queries in StatIQ span two radically different modalities:
* **Structured OpenAPI contracts:** exact route verbs, parameter names, HTTP codes (`400`, `422`), and business status identifiers (`104`, `Draft 010`).
* **Narrative methodology & RBAC manuals:** conceptual workflows, rules, and role matrices.

Pure dense vector search suffers severe recall degradation on exact alphanumeric codes (semantic dilution) and mixes raw JSON schema chunks into business-user answers (context pollution). Conversely, calling an LLM for query routing or running a neural cross-encoder reranker on CPU violates the `p95 <= 95 ms` pre-generation SLA (`NFR-01`) and increases external API costs.

## Decision

Combine two lightweight, deterministic, CPU-only mechanisms:
1. **`LocalIntentRouter` (Pre-Retrieval):** Classifies each incoming query into `API_REQUEST`, `ROLES_AND_ACCESS`, `PROCESS_GUIDELINE`, or `METHODOLOGY_REGULATION` using in-memory cosine similarity against pre-computed domain anchor vectors plus deterministic keyword guards. On **multi-domain keyword collisions**, the router defers to pure vector cosine similarity rather than forcing a brittle static override. The computed query embedding is returned in `RoutingResult` and reused directly by `RetrievalService` (single-pass embedding).
2. **`RetrievalService` (Hybrid RRF + Domain Heuristics):** Executes parallel PostgreSQL lexical (`tsvector` GIN) and dense (`pgvector` HNSW) lookups, merges ranked lists using parameter-free **Reciprocal Rank Fusion** ($\text{RRF}(d) = \sum \frac{1}{60 + r_i(d)}$), and applies configurable domain multipliers (`swagger-penalty-multiplier=0.45` for non-API queries, `swagger-boost-multiplier=1.25` for API queries, `rbac-boost-multiplier=1.15` for RBAC queries).

## Alternatives Considered

| Alternative | Pros | Cons / Reason Rejected |
|---|---|---|
| **Pure Dense Vector $k$-NN (`Naive Dense RAG`)** | Simple single-index lookup; low latency (<15 ms). | Fails on exact alphanumeric codes/error IDs and leaks JSON schemas into procedural prompts. Retained strictly as the **empirical comparison baseline** in `docs/verification_plan.md`. |
| **LLM-Based Query Router / Classifier** | High zero-shot accuracy on unusual phrasing and nuanced multi-intent queries. | Adds 300–1,000+ ms external API latency (breaches `NFR-01`), consumes extra tokens per query (increases financial risk `RSK-07`), and reduces determinism. |
| **Cross-Encoder Neural Reranker (e.g., BGE-Reranker)** | Strong pairwise relevance scoring on top-N candidates. | On CPU-only hardware, quadratic self-attention reranking adds ~150–350 ms per query, breaching the `p95 <= 95 ms` pre-generation SLA (`NFR-01`). |
| **Static Keyword-Only Router** | Zero compute overhead; trivially inspectable. | Brittle on paraphrases and ambiguous multi-keyword queries (e.g., asking for *"role permissions on an API endpoint"*). |

## Trade-offs & Consequences

* **Positive:**
  * Exact error codes and endpoint names are surfaced reliably via `tsvector` GIN while conceptual queries remain covered by HNSW dense vectors.
  * Sub-millisecond anchor scoring and single-pass query embedding keep total pre-generation latency well inside the `<= 95 ms` target budget (`25 + 35 + 35 ms`).
  * Zero external API cost for routing and fusion.
* **Negative / Accepted Risks:**
  * Domain anchor phrases and penalty/boost multipliers (`0.45`, `1.25`, `1.15`) are tunable hyperparameters that must be empirically validated against the full 250-query testbed in Sprint 4 (`STATIQ-17`) rather than assumed optimal from the 4-file PoC corpus.
