# Software Requirements Specification (SRS): StatIQ Knowledge Discovery System

## 1. Introduction & Scope Definition

### 1.1. Purpose
This document specifies the complete functional and non-functional requirements for the **StatIQ platform** — an enterprise-grade Retrieval-Augmented Generation (RAG) system with hybrid semantic routing designed for heterogeneous corporate regulations and OpenAPI 3.0 service contracts.

### 1.2. System Scope & Boundaries
* **In-Scope (MVP Deliverables):**
  * Automated startup ingestion (`ApplicationRunner` scanning `./documents`) and AST parsing of OpenAPI 3.0 (JSON/YAML) and Markdown documentation.
  * Unified PostgreSQL 16 + pgvector storage co-locating relational metadata, lexical tsvectors, and vector embeddings.
  * Pre-retrieval semantic intent routing with keyword overrides.
  * Hybrid sparse-dense retrieval fused via Reciprocal Rank Fusion (RRF).
  * Synchronous JSON `POST /api/chat` contract with deterministic `[INSUFFICIENT_CONTEXT]` refusal and source citations.
  * Dual-persona presentation (`User` vs. `Analyst`).
  * Automated Mermaid process diagram validation and client-side SVG rendering.
  * Containerized deployment configuration using Docker Compose.
* **Out-of-Scope / Target Extensions (System Boundaries & Exclusions):**
  * **Target Extensions (Post-MVP):** Server-Sent Events (SSE) token streaming and on-demand multipart file ingestion (`POST /api/ingest`).
  * Processing non-searchable scanned PDFs, OCR layout reconstruction, or audio/video media streams.
  * Multi-region distributed database clustering or cross-datacenter replication.
  * Direct write-back or mutating transaction execution into external production APIs (Tool Calling / Agentic Mutations); the platform functions strictly as a read-only knowledge discovery engine.

### 1.3. Prioritization Framework (MoSCoW)
Requirements are prioritized using the MoSCoW framework:
* **Must Have (M):** Mandatory baseline requirements verified at pre-defense and milestone reviews.
* **Should Have (S):** Critical architectural capabilities required for enterprise reliability.
* **Could Have (C):** Non-critical operational enhancements implemented if milestone schedule permits.
* **Won't Have (W):** Explicitly excluded out-of-scope capabilities (non-goals defined in Section 1.2: write-back API mutations, deep OCR layout reconstruction, and multi-region database clustering) deferred beyond the diploma project scope.

---

## 2. User Roles & Operating Personas

1. **General Operational User (`User` Mode):** Business methodology specialists, registry operators, and operational support staff requiring structured procedural guidance, step-by-step instructions, business definitions, and visual workflow graphs. Raw JSON schemas and transport headers are abstracted away.
2. **Technical Integration Analyst (`Analyst` Mode):** System analysts, backend engineers, and enterprise integration specialists requiring exact REST endpoint signatures, path parameters, data types, nested request/response JSON schemas, and error code mappings.

---

## 3. Functional Requirements (FR)

### FR-01: Two-Pass OpenAPI AST Parsing and Graph Cycle Detection
* **Priority:** Must Have (M)
* **Description:** The system shall ingest OpenAPI 3.0 / Swagger 2.0 specifications (JSON/YAML) and decompose them via an Abstract Syntax Tree (AST) parser into self-contained semantic units using a memory-bounded two-pass streaming pipeline.
* **Functional Scope:**
  1. **Pass 1 (Streaming Schema Indexing):** The parser shall stream through `components/schemas` without building full-tree DOM heap models, indexing raw schema definitions into an in-memory or database lookup registry.
  2. **Pass 2 (Operation Extraction):** The parser shall stream through `paths`, isolating each individual HTTP operation (Method + Path) as an atomic unit.
  3. **Cycle-Safe Schema Resolution:** The parser shall recursively resolve `$ref` pointers by tracking the active traversal URI stack. If a `$ref` pointer target already exists in the current traversal path (`visited_refs.contains(pointer)`), it shall be immediately identified as a graph cycle and terminated with `{"$ref_cycle": "path/to/target"}`. Non-cyclical nested structures shall be resolved up to a maximum depth of 10.
* **Verification & Acceptance Criteria:**
  * **Test Case FR-01.1:** Ingest an enterprise OpenAPI 3.0 file containing recursive data models (e.g., self-referencing category trees) and linear models nested 7 levels deep.
  * **Pass Condition:** 100% of endpoints are parsed into atomic units; zero `StackOverflowError` exceptions occur; recursive cycles are terminated with `{"$ref_cycle": ...}`; linear models nested up to 10 levels deep are fully preserved without premature truncation.

### FR-02: Two-Tier Structural Markdown Ingestion
* **Priority:** Must Have (M)
* **Description:** The system shall ingest semi-structured corporate guidelines and manuals formatted in Markdown, bounding chunk sizes to the embedding model's vocabulary limit.
* **Functional Scope:**
  1. The primary parser shall segment documents along structural header boundaries (`#`, `##`, `###`) to preserve thematic cohesion.
  2. Token lengths shall be evaluated strictly using the underlying embedding model's tokenizer (BERT WordPiece / `E5-Small-v2` vocabulary).
  3. If a section bounded by headers exceeds 450 WordPiece tokens (guaranteeing adherence to the 512-token model ceiling alongside the `passage: ` prefix), the parser shall apply secondary recursive window chunking (target window: 400 tokens, overlap: 50 tokens).
  4. All child chunks shall inherit the complete breadcrumb header metadata hierarchy (e.g., `Document > Chapter 2 > Section 2.1`).
* **Verification & Acceptance Criteria:**
  * **Test Case FR-02.1:** Ingest a 50+ page regulatory document containing sections exceeding 2000 WordPiece tokens.
  * **Pass Condition:** Zero generated chunks exceed 450 WordPiece tokens; 100% of chunks retain full breadcrumb path metadata in their relational metadata payload.

### FR-03: Pre-Retrieval Intent Routing with Ambiguity Disambiguation
* **Priority:** Must Have (M)
* **Description:** The system shall classify incoming user queries into discrete domain intents prior to database query execution to isolate target document silos.
* **Functional Scope:**
  1. The router shall categorize queries into: `API_REQUEST`, `ROLES_AND_ACCESS`, `PROCESS_GUIDELINE`, or `METHODOLOGY_REGULATION`.
  2. Classification shall be performed via vector cosine similarity against pre-computed domain anchor embeddings in JVM memory, combined with deterministic keyword guards.
  3. **Collision Disambiguation Rule:** If a query contains conflicting keyword triggers across multiple domains (e.g., querying access roles for a specific API endpoint), the keyword guard shall not force a static override; instead, routing shall automatically defer to semantic vector cosine proximity over domain anchor clusters.
* **Verification & Acceptance Criteria:**
  * **Test Case FR-03.1:** Execute an automated benchmark against a curated test suite of $N = 200$ balanced queries (50 per domain intent, including 20 multi-keyword boundary queries).
  * **Pass Condition:** Intent classification accuracy achieves $\ge 90\%$ ($p < 0.05$ with statistical power $\beta = 0.8$) without external LLM calls.

### FR-04: Hybrid Sparse-Dense Retrieval Execution
* **Priority:** Must Have (M)
* **Description:** The system shall execute parallel lexical inverted search and dense vector proximity search, merging candidates using Reciprocal Rank Fusion (RRF).
* **Functional Scope:**
  1. Lexical retrieval shall execute PostgreSQL full-text search (`tsvector` with inverted GIN indexing).
  2. Dense retrieval shall execute HNSW approximate nearest neighbor search on 384-dimensional embeddings (`pgvector`).
  3. Candidates shall be fused via Reciprocal Rank Fusion ($RRF(d) = \sum \frac{1}{60 + r(d)}$), applying domain penalties to suppress out-of-intent silos.
* **Verification & Acceptance Criteria:**
  * **Test Case FR-04.1:** Query the system using a curated synthetic dataset containing 50 unique alphanumeric tokens (exact error codes, parameter keys, endpoint verbs) assigned uniquely to single parent documents.
  * **Pass Condition:** The target document containing the unique token appears in Top-3 retrieved candidates in 100% of test runs. Across broader queries with repeated tokens, Mean Reciprocal Rank satisfies $MRR \ge 0.85$.

### FR-05: Grounded Response Generation and Deterministic Refusal
* **Priority:** Must Have (M)
* **Description:** The generative engine shall synthesize responses strictly from retrieved context chunks and deterministically refuse out-of-domain queries.
* **Functional Scope:**
  1. When retrieved context does not contain sufficient factual evidence, the model shall return a standardized machine-readable refusal payload: `[INSUFFICIENT_CONTEXT]`.
  2. Every generative response shall include source citations referencing the exact source filename, section title, and endpoint path.
* **Verification & Acceptance Criteria:**
  * **Test Case FR-05.1:** Submit 50 out-of-domain evaluation prompts under standardized deterministic generation settings (`gemini-3.5-flash-lite` with `thinking_level=MINIMAL` and strict frozen `system_instruction`; `temperature = 0.0` applied solely on the Anthropic Claude fallback provider).
  * **Pass Condition:** The system outputs the `[INSUFFICIENT_CONTEXT]` refusal token in $\ge 95\%$ of test runs, demonstrating absence of external hallucinations.

### FR-06: Dual-Role Adaptive Output Formatting
* **Priority:** Must Have (M)
* **Description:** The system shall adapt prompt construction and output formatting based on the active user role (`User` vs. `Analyst`).
* **Functional Scope:**
  1. In `User` mode, responses shall present natural-language summaries, operational steps, and visual diagrams. Raw JSON schema payload trees and transport headers shall be strictly omitted.
  2. In `Analyst` mode, responses shall include HTTP methods, path URLs, parameter types, JSON schema definitions, and response codes.
* **Verification & Acceptance Criteria:**
  * **Test Case FR-06.1:** Submit 30 identical technical inquiries across both `User` and `Analyst` modes.
  * **Pass Condition:** Zero `User` mode responses contain valid multi-line JSON payload objects (verified via AST JSON parser validation); 100% of `Analyst` mode responses contain valid schema blocks.

### FR-07: Interactive Workflow & State Diagram Rendering
* **Priority:** Should Have (S)
* **Description:** The system shall detect procedural state lifecycles and render interactive visual workflow graphs.
* **Functional Scope:**
  1. The LLM pipeline shall output Mermaid.js syntax (`graph TD` or `sequenceDiagram`) for multi-step lifecycles.
  2. A server-side post-processing layer shall validate Mermaid syntax validity before delivery to the client.
* **Verification & Acceptance Criteria:**
  * **Test Case FR-07.1:** Query a multi-state processing lifecycle.
  * **Pass Condition:** The frontend client parses and renders an interactive SVG graph without syntax compilation errors.

### FR-08: Multi-Provider LLM Fallback Orchestration
* **Priority:** Should Have (S)
* **Description:** The system shall maintain high availability across external generative LLM APIs through an automated fallback and retry pipeline.
* **Functional Scope:**
  1. Primary inference requests shall target Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`, officially replacing deprecated `gemini-2.5-flash`). Because sampling parameters (`temperature`, `top_p`, `top_k`) are deprecated on `gemini-3.5-flash-lite`, output determinism is enforced via `thinking_level=MINIMAL` and a strict frozen `system_instruction`.
  2. If the primary provider returns HTTP 429, 503, or times out after 6000 ms, the system shall execute an exponential backoff retry loop and failover to the secondary fallback provider (Anthropic Claude 3.5 Sonnet with `temperature=0.0`), returning a synchronous JSON response in the MVP. *(Note: Server-Sent Events (SSE) streaming with keep-alive heartbeats is specified as a Target Extension beyond the MVP).*
* **Verification & Acceptance Criteria:**
  * **Test Case FR-08.1:** Simulate a forced HTTP 429 response on the primary LLM client during a synchronous `POST /api/chat` request.
  * **Pass Condition:** The fallback provider is invoked transparently and the complete synchronous JSON response is delivered to the client without HTTP error propagation.

### FR-09: Semantic Query Result Caching
* **Priority:** Could Have (C)
* **Description:** The system may cache high-confidence query responses in Redis or local cache based on query vector similarity ($\ge 0.96$) to reduce LLM token expenditure.
* **Verification Criteria:** Verified reduction in repeated query execution latency to $< 10 \text{ ms}$.

### FR-10: Automated Synthetic Evaluation Query Generation
* **Priority:** Could Have (C)
* **Description:** The system may incorporate automated synthetic question generation over ingested chunks using offline LLM prompts to expand evaluation testbeds.
* **Verification Criteria:** Generation of at least 100 synthetically grounded QA pairs matching document citations.

---

## 4. Non-Functional Requirements (NFR)

### NFR-01: Retrieval Latency SLA under Sustained Concurrency
* **Priority:** Must Have (M)
* **Description:** The internal retrieval and context assembly pipeline shall maintain strict latency boundaries on a defined reference hardware profile under concurrent load.
* **Reference Benchmark Environment:**
  * CPU: 4 dedicated vCPUs (x86_64 architecture, AVX2 instruction set enabled).
  * Memory: 8 GB RAM.
  * Storage: NVMe SSD.
* **Quantifiable Latency Thresholds (p95 under 10 concurrent clients, post-50 warm-up requests):**
  * Pre-retrieval intent classification + in-process query vectorization (ONNX E5-Small-v2, 384D): $t \le 25 \text{ ms}$.
  * Hybrid database search execution (PostgreSQL RRF): $t \le 35 \text{ ms}$.
  * Application orchestration & prompt assembly overhead: $t \le 35 \text{ ms}$.
  * Total pre-generation retrieval latency: $t_{\text{total}} \le 95 \text{ ms}$.
* **Verification Method:** Automated Gatling load benchmark measuring internal telemetry across 500 consecutive test queries with 10 concurrent virtual users following a 50-request warm-up phase.

### NFR-02: Data Co-Location & ACID Transactional Consistency
* **Priority:** Must Have (M)
* **Description:** Document chunks, relational access matrices, inverted text indexes, and HNSW vector embeddings shall reside within a single ACID-compliant database boundary.
* **Quantifiable Metric:**
  * Zero dual-write synchronization drift between document metadata and vector embeddings ($0\%$ inconsistency across crash restarts).
* **Verification Method:** Automated integration test injecting document updates during simulated kill-9 database process termination; verified via SQL integrity checks.

### NFR-03: Hardware Compute Footprint & Two-Pass Memory Bounding
* **Priority:** Must Have (M)
* **Description:** The backend service and in-process vectorization shall execute on CPU-only infrastructure within bounded memory limits.
* **Quantifiable Metrics:**
  * Continuous document ingestion peak heap allocation: $\le 1500 \text{ MB}$ RAM.
  * Idle JVM memory allocation: $\le 512 \text{ MB}$ RAM.
  * Ingestion pipeline shall utilize Jackson two-pass streaming parsing to prevent full-DOM heap exhaustion during multi-megabyte specification ingestion.
* **Verification Method:** Memory profiling using VisualVM / Micrometer telemetry under continuous indexing of a 50,000-line OpenAPI specification.

### NFR-04: Concurrency & Virtual Thread Pinning Prevention
* **Priority:** Must Have (M)
* **Description:** The system shall leverage Java 21 Virtual Threads (Project Loom) for high-concurrency request routing while preventing carrier thread pinning during JNI native inference calls.
* **Quantifiable Metrics:**
  * JNI ONNX runtime calls shall be strictly isolated inside a dedicated `FixedThreadPool` sized to physical CPU cores.
  * Zero pinned carrier thread events recorded during continuous vectorization load.
* **Verification Method:** Continuous execution profiling using JDK Flight Recorder (JFR) monitoring the `jdk.VirtualThreadPinned` event, and execution with JVM argument `-Djdk.tracePinnedThreads=full`, confirming zero pinned thread events during load testing.

### NFR-05: Enterprise Security & Secret Sanitization
* **Priority:** Must Have (M)
* **Description:** Proprietary enterprise documentation, API tokens, and internal credentials shall be protected against unauthorized disclosure.
* **Quantifiable Metrics:**
  * Zero external transmission of proprietary corporate credentials or private API keys.
  * 100% of sensitive configuration parameters injected strictly via encrypted environment variables; zero hardcoded secrets in version control history.
  * Embeddings computed entirely in-process; all external LLM communications enforced via TLS 1.3.
* **Verification Method:** Automated static application security testing (SAST) and git-secrets commit history scanning.

### NFR-06: OpenAPI Specification Compatibility
* **Priority:** Should Have (S)
* **Description:** The API ingestion parser shall achieve syntax compliance with the official OpenAPI Specification Version 3.0.3.
* **Quantifiable Metric:**
  * $100\%$ parsing success across valid Swagger 2.0 and OpenAPI 3.0.x contracts in JSON and YAML formats.
* **Verification Method:** Execution of the OpenAPI Initiative test suite through `SwaggerSplitter`.

---

## 5. Prioritized Product Backlog (MoSCoW & Week 4 Status)

To satisfy PA2 backlog traceability, the table below decomposes the StatIQ scope into prioritized backlog items mapped to `FR-*`/`NFR-*`, YouTrack issues, hour estimates (aligned with the 150-hour budget in `docs/project_management.md`), target sprint/week, and Week 4 status.

| Backlog ID | User Story / Backlog Item | Linked Req. | Priority | Effort (h) | YouTrack / Sprint | Status (Week 4) |
|---|---|---|---|---:|---|---|
| **BL-01** | As a stakeholder, I want validated problem scope, literature synthesis, and architecture baselines before implementation. | All | **Must (M)** | 45 | `STATIQ-1..11` (PA1, W1–W3) | Done |
| **BL-02** | As an engineer, I want a unified PostgreSQL 16 + `pgvector` schema (HNSW + GIN) with Flyway migrations and Docker DB container. | `NFR-02`, `NFR-03` | **Must (M)** | 6 | `STATIQ-12` (PA2, W4) | PoC Verified |
| **BL-03** | As an engineer, I want in-process ONNX `e5-small-v2-q` (384D) inference isolated in a dedicated `FixedThreadPool` to avoid Loom pinning. | `NFR-03`, `NFR-04`, `NFR-05` | **Must (M)** | 5 | `STATIQ-12` (PA2, W4) | PoC Verified |
| **BL-04** | As a student/reviewer, I want PA2 design package (SRS backlog, ISO 29148/42010 check, 7 diagrams, 4 ADRs, PoC report, financial Risk Register). | All | **Must (M)** | 4 | `STATIQ-12` (PA2, W4) | In Progress (PA2) |
| **BL-05** | As an analyst, I want two-pass streaming OpenAPI AST ingestion with cycle detection (`depth <= 10`) and WordPiece-bounded Markdown chunking via `ApplicationRunner`. | `FR-01`, `FR-02`, `NFR-06` | **Must (M)** | 8 | `STATIQ-13` (Sprint 2, W5) | PoC Verified / Hardening |
| **BL-06** | As a researcher, I want the synthetic corpus expanded from 4 PoC files (11 ops) to 85 OpenAPI ops and >140 pages of Markdown regulations. | `FR-01`, `FR-02`, `NFR-06` | **Must (M)** | 7 | `STATIQ-13` (Sprint 2, W5) | Planned (W5) |
| **BL-07** | As a user, I want single-pass `LocalIntentRouter` classification and hybrid `tsvector` + HNSW RRF (`k=60`) retrieval with domain penalties. | `FR-03`, `FR-04`, `NFR-01` | **Must (M)** | 8 | `STATIQ-14` (Sprint 2, W6) | PoC Verified / Tuning |
| **BL-08** | As an operator, I want `gemini-3.5-flash-lite` (`thinking_level=MINIMAL` + frozen `system_instruction`), Anthropic fallback (`temp=0.0`), `[INSUFFICIENT_CONTEXT]`, and Mermaid healing. | `FR-05`, `FR-06`, `FR-07`, `FR-08`, `NFR-05` | **Should (S)** | 7 | `STATIQ-14` (Sprint 2, W6) | PoC Verified / Hardening |
| **BL-09** | As a user/analyst, I want a polished responsive React web UI evolved from the early clickable prototype (error states, skeleton loaders, Mermaid SVG, E2E integration). | `FR-06`, `FR-07`, `FR-05` | **Must (M)** | 18 | `STATIQ-15` (Sprint 3, W7–W8) | Early Clickable Prototype |
| **BL-10** | As a researcher, I want 250 ground-truth annotated evaluation queries (incl. 50 exact-code & 50 OOD refusal prompts) locked before benchmarking. | `FR-03`, `FR-04`, `FR-05`, `FR-06` | **Must (M)** | 12 | `STATIQ-16` (Sprint 3, W8) | Planned (W8) |
| **BL-11** | As a committee member, I want empirical benchmarking comparing StatIQ vs. Naive Dense RAG baseline with paired bootstrap / McNemar significance tests. | `FR-03`, `FR-04`, `FR-05`, `FR-06` | **Must (M)** | 10 | `STATIQ-17` (Sprint 4, W9) | Planned (W9) |
| **BL-12** | As an architect, I want Gatling load testing (`C=10`, `p95 <= 95 ms`), memory profiling (`<= 1500 MB`), and JFR zero-pinning audit (`jdk.VirtualThreadPinned`). | `NFR-01`, `NFR-03`, `NFR-04` | **Must (M)** | 6 | `STATIQ-18` (Sprint 4, W9) | Planned (W9) |
| **BL-13** | As a student, I want bi-weekly supervisor reviews, thesis documentation, and final defense slides. | All | **Must (M)** | 8 | `STATIQ-19` (Sprint 4, W10) | Planned (W10) |
| **BL-14** | As an evaluator, I want full multi-container Docker Compose packaging (`backend` + `frontend` + `postgres`), clean-env audit, and SAST/secret scan. | `NFR-05` | **Must (M)** | 6 | `STATIQ-20` (Sprint 4, W10) | Planned (W10) |
| **BL-15** | Semantic query result caching (`>= 0.96` similarity) to lower repeat LLM latency and API cost. | `FR-09` | **Could (C)** | — | Post-MVP Backlog | Deferred (Won't Commit in MVP) |
| **BL-16** | Automated synthetic QA pair generation, SSE token streaming, and `POST /api/ingest` multipart endpoint. | `FR-10` (+ §1.2 Ext.) | **Could (C) / Won't (W)** | — | Target Extensions | Out-of-Scope (MVP) |

**Total Committed Effort (BL-01..BL-14):** `45 + 6 + 5 + 4 + 8 + 7 + 8 + 7 + 18 + 12 + 10 + 6 + 8 + 6 = 150 hours`.

---

## 6. Requirements Traceability Matrix (RTM — Objectives ↔ Stakeholders ↔ FR/NFR ↔ Tests)

| Proposal Objective | Stakeholder Finding (`interviews.md`) | Derived Requirement | Primary Verification / Acceptance Test |
|---|---|---|---|
| **Objective 1 (Validation)** | Analysts confirm manual contract cross-referencing across silos is slow and error-prone; exact schemas required. | **FR-01, FR-06** | `SwaggerSplitterTest`, `ChatControllerIntegrationTest`, `App.test.tsx` |
| **Objective 2 (Ingestion)** | Naive character chunking breaks JSON schema nesting and parameter context. | **FR-01, FR-02, NFR-06** | `SwaggerSplitterTest`, `DocumentIndexerTest`, `IngestionIntegrationTest` |
| **Objective 3 (Hybrid Search)** | Pure vector search fails on exact numeric status codes and parameter IDs. | **FR-04, NFR-01** | `RetrievalServiceIntegrationTest`, Sprint 4 250-query benchmark & Gatling |
| **Objective 4 (Semantic Routing)** | Cross-domain documentation causes context contamination and parameter drift. | **FR-03, FR-05** | `LocalIntentRouterTest`, `ChatControllerIntegrationTest`, 50-OOD suite |
| **Objective 5 (Web Client & UX)** | Operators require visual state graphs; methodologists reject raw JSON schemas. | **FR-06, FR-07** | `MermaidPostProcessorTest`, `MermaidDiagram.test.tsx`, `App.test.tsx` |
| **Objective 6 (Evaluation)** | Lack of empirical baseline comparison undermines architectural credibility. | **NFR-01, NFR-03, NFR-04** | `OnnxEmbeddingServiceTest`, `SystemIntegrationTest`, Gatling + JFR (W9) |

---

## 7. Complete Verification Protocol & Test Mapping (FR-01..FR-10, NFR-01..NFR-06)

| Requirement ID | Priority | Concrete Repository Test Class / Method(s) & Planned Benchmarks | Pass / Fail Acceptance Criteria |
|---|---|---|---|
| **FR-01** | Must (M) | `SwaggerSplitterTest` (`splitsYamlAndJsonCorpusSpecsIntoAtomicOperationsWithMetadata`, `expandsSevenLevelLinearDtoChainAndDuplicatesSharedSiblingSchemasWithoutTruncation`, `terminatesCyclicSchemaRefsDeterministicallyWithoutStackOverflow`, `resolvesRefsInsideAllOfOneOfAnyOfParametersAndCapsDepthAtTen`); `IngestionIntegrationTest` | $100\%$ endpoints parsed; cyclic `$ref` terminated with `{"$ref_cycle": ...}`; depth capped at 10; zero `StackOverflowError`. |
| **FR-02** | Must (M) | `DocumentIndexerTest` (`nativeWordPieceTokenizerLoadsFromClasspathAndCountsTokensAccurately`, `splitsMarkdownByHeadersAndAssignsDocTypesAndBreadcrumbs`, `enforcesMax450WordPieceTokenCeilingAndPreservesBreadcrumbsOnVeryLongSection`, `usesHeuristicFallbackWhenTokenizerResourceIsMissing`) | Zero chunks $>450$ WordPiece tokens; $100\%$ child chunks retain breadcrumb hierarchy. |
| **FR-03** | Must (M) | `LocalIntentRouterTest` (`classifiesAllFourDomainIntentsUsingRealOnnxEmbeddings`, `resolvesMultiDomainKeywordCollisionByCosineSimilarityWithoutOverride`, `collisionOnRealEmbeddingsMatchesRawCosineWinner`, `embedsIncomingQueryExactlyOncePerRouteInvocation`) + Planned `N=200` Intent Benchmark (`STATIQ-17`, W9) | $\ge 90\%$ routing accuracy across $N=200$ balanced queries without external LLM calls; collisions resolved via cosine proximity. |
| **FR-04** | Must (M) | `RetrievalServiceIntegrationTest` (`retrievesError104AndDraft010InTop3ViaParallelHybridRrfSearch`, `appliesSwaggerPenaltyForProcessQueriesAndSwaggerBoostForApiQueries`, `computesExactRrfFormulaAcrossDenseAndLexicalRanks`, `reusesSingleQueryEmbeddingAcrossRouterAndRetrievalWithoutDoubleEmbedding`) + Planned 250-query Benchmark (`STATIQ-17`, W9) | $100\%$ Top-3 recall on unique token subset; $MRR \ge 0.85$, $\text{Recall@3} \ge 90\%$, $\text{Recall@5} \ge 95\%$ vs. Naive Dense RAG baseline. |
| **FR-05** | Must (M) | `ChatControllerIntegrationTest` (`normalizesInsufficientContextRefusalWithEmptySources`), `App.test.tsx` (`renders friendly refusal card for [INSUFFICIENT_CONTEXT]...`) + Planned 50-OOD Prompt Suite (`STATIQ-17`, W9) | $\ge 95\%$ emission of `[INSUFFICIENT_CONTEXT]` on 50 OOD prompts (`gemini-3.5-flash-lite`, `thinking_level=MINIMAL` + strict `system_instruction`; `temp=0.0` on Anthropic fallback); $100\%$ citation completeness on grounded queries. |
| **FR-06** | Must (M) | `ChatControllerIntegrationTest` (`userModeStripsJsonObjectsOutsideMermaidWhilePreservingMermaidAndCitations`, `analystModePreservesEndpointSignatureAndJsonSchema`), `App.test.tsx` (`switches between User and Analyst roles...`) + Planned 30-pair Check (`STATIQ-17`, W9) | Zero multi-line JSON objects in `User` mode; $100\%$ valid schema blocks in `Analyst` mode across 30 paired prompts. |
| **FR-07** | Should (S) | `MermaidPostProcessorTest` (all 4 methods: `normalizesGluedSyntaxEntitiesQuotesAndPreservesValidDiagram`, `acceptsValidHeadersAndHealsBareGraphKeyword`, `downgradesInvalidDiagramHeaderToTextFenceToPreventClientCrash`, `closesUnclosedTrailingMermaidFence`), `MermaidDiagram.test.tsx` (2 tests) | Valid Mermaid blocks render SVG cleanly; invalid blocks downgrade/fallback without client crash. |
| **FR-08** | Should (S) | `ChatControllerIntegrationTest` (`retriesWithExponentialBackoffAndFailsOverToFallbackOn429Or503OrTimeout`, `recoversOnRetryWithoutCallingFallbackAndReturns503WhenBothFail`), `LlmConfigBindingTest` (2 tests) + Sprint 2 `thinking_level=MINIMAL` alignment (`STATIQ-14`) | Forced HTTP 429/503/timeout on `gemini-3.5-flash-lite` triggers retry + Anthropic Claude failover returning valid synchronous JSON; `503` when both fail. |
| **FR-09** | Could (C) | Deferred post-MVP (planned Redis/local semantic cache benchmark if implemented) | Repeated query latency $< 10\text{ ms}$ at cosine similarity $\ge 0.96$ (deferred). |
| **FR-10** | Could (C) | Deferred post-MVP (planned offline synthetic QA script) | $\ge 100$ grounded synthetic QA pairs with verified citations (deferred). |
| **NFR-01** | Must (M) | Planned **Gatling Load Test** (`STATIQ-18`, W9) on Reference Environment (4 vCPU, 8 GB RAM, NVMe) | Pre-generation retrieval latency $t_{\text{total}} \le 95\text{ ms}$ (p95) at $C=10$ concurrent users after 50 warm-up requests. |
| **NFR-02** | Must (M) | `SystemIntegrationTest` (`flywayMigrationCreatesExtensionTableAndIndexes`), `IngestionIntegrationTest` (`ingestsSyntheticCorpusOnStartupIsIdempotentAndUpdatesApiStatus`) + Planned crash-restart check (`STATIQ-18`, W9) | $0\%$ metadata-to-vector drift or orphaned records across restarts and re-ingestion. |
| **NFR-03** | Must (M) | `SwaggerSplitterTest` (streaming AST & depth cap) + Planned **VisualVM / Micrometer Heap Profile** (`STATIQ-18`, W9) | Peak ingestion heap $\le 1500\text{ MB}$ on 50,000-line OpenAPI contract; idle heap $\le 512\text{ MB}$. |
| **NFR-04** | Must (M) | `OnnxEmbeddingServiceTest` (all 3 methods verifying platform-thread execution), `SystemIntegrationTest` (`injectedEmbeddingModelBeanDelegatesToPlatformThreadPool`) + Planned **JFR Audit** (`STATIQ-18`, W9) | Zero `jdk.VirtualThreadPinned` events in JFR and `-Djdk.tracePinnedThreads=full` under load. |
| **NFR-05** | Must (M) | `LlmConfigBindingTest` (`handlesQuotedApiKeyAndRejectsBlankOrPlaceholderKeys`) + `.gitignore` / Git secret audit + Planned **SAST / git-secrets Scan** (`STATIQ-20`, W10) | 100% TLS 1.3 outbound LLM calls; zero hardcoded secrets or PII in Git history. |
| **NFR-06** | Should (S) | `SwaggerSplitterTest` (OpenAPI 3.0 YAML/JSON corpus) + Planned expanded 85-operation OpenAPI 3.0.x suite (`STATIQ-13`, W5) | $100\%$ parsing success across valid Swagger 2.0 / OpenAPI 3.0.x JSON & YAML test contracts. |