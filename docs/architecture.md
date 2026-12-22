# Architectural Description and Structural Models: StatIQ Platform

| Metadata | Value |
|---|---|
| **Document ID** | `STATIQ-ARCH-PA2` |
| **Milestone** | PA2 — Project Plan, Requirements and Design (Week 4) |
| **Submission Deadline** | 27 December 2026, 23:59 |
| **Standards Alignment** | ISO/IEC/IEEE 42010:2022 (`docs/standards_check.md`) |
| **Design Decisions** | `docs/adr/ADR-01` .. `docs/adr/ADR-04` |

---

## 1. Architectural Principles & Summary

The **StatIQ platform** is engineered as a modular monolithic Retrieval-Augmented Generation (RAG) system with localized semantic intent routing. It unifies semi-structured corporate guidelines (Markdown) and deeply nested OpenAPI 3.0 / Swagger contracts inside a single ACID database boundary.

### Core Architectural Decisions (Full Rationale in `docs/adr/`):
1. **Unified PostgreSQL 16 + `pgvector` Store (`ADR-01`):** Co-locates relational metadata, generated `tsvector` GIN full-text index, and 384D HNSW cosine vector index inside `statiq_embeddings` (`NFR-02`).
2. **In-Process ONNX with `FixedThreadPool` Isolation (`ADR-02`):** Runs quantized `e5-small-v2-q` (384D) inside the JVM on a dedicated platform thread pool sized to CPU cores to eliminate Java 21 Virtual Thread carrier pinning (`NFR-03`, `NFR-04`, `NFR-05`).
3. **Hybrid RRF (`k=60`) + `LocalIntentRouter` (`ADR-03`):** Single-pass query embedding reused across domain routing and parallel lexical/dense search with Swagger Penalty/Boost multipliers (`FR-03`, `FR-04`, `NFR-01`).
4. **Synchronous JSON MVP & `gemini-3.5-flash-lite` Failover (`ADR-04`):** Atomic JSON responses via `POST /api/chat` enable full-document `MermaidPostProcessor` validation, User-mode JSON stripping, and `[INSUFFICIENT_CONTEXT]` normalization; `gemini-3.5-flash-lite` (`thinking_level=MINIMAL` + frozen `system_instruction`) fails over to Anthropic Claude (`temperature=0.0`) on HTTP `429`/`503`/timeout (`FR-05`..`FR-08`). *SSE Streaming and `POST /api/ingest` remain Out-of-Scope / Target Extensions.*

> **Editable Sources & Exports:** Every diagram below links to its authoritative editable Mermaid source (`diagrams/sources/<name>.mmd`) and rendered PNG export (`diagrams/<name>.png`). Each diagram includes the four required PA2 explanations: **Purpose**, **Elements**, **Alternatives Considered**, and **Link to Implementation**.

---

## 2. Diagram 1 — System Context (Level 1)

* **Editable Source:** [`diagrams/sources/system_context.mmd`](../diagrams/sources/system_context.mmd) | **Export:** [`diagrams/system_context.png`](../diagrams/system_context.png)

![System Context Diagram](../diagrams/system_context.png)

* **Purpose:** Establishes the StatIQ system boundary, external human/system actors, upstream document sources, unified persistence, and external hosted LLM dependencies over TLS 1.3.
* **Elements:** `Integration & System Analyst`, `Business & Support Operator`, `Startup Runner (ApplicationRunner)`, `OpenAPI 3.0 / Swagger Specs`, `Corporate Guidelines (Markdown)`, `StatIQ Core Knowledge Engine`, `PostgreSQL 16 + pgvector`, `Google Gemini 3.5 Flash-Lite` (primary), `Anthropic Claude 3.5 Sonnet` (fallback).
* **Alternatives Considered:** Multi-service microservices topology with an external Python embedding service and HTTP upload gateway (`POST /api/ingest`) was rejected for MVP due to higher failure surface, extra network latency inside the `95 ms` SLA, and unnecessary operational burden (`ADR-01`, `ADR-02`).
* **Link to Implementation:** `StatiqApplication.java`, `IngestionStartupRunner.java`, `ChatController.java`, `LlmClientOrchestrator.java`, `GeminiLlmClient.java`, `AnthropicFallbackLlmClient.java`, `docker-compose.yml`, `./documents/`.

---

## 3. Diagram 2 — Use Case Model

* **Editable Source:** [`diagrams/sources/use_case.mmd`](../diagrams/sources/use_case.mmd) | **Export:** [`diagrams/use_case.png`](../diagrams/use_case.png)

![Use Case Diagram](../diagrams/use_case.png)

* **Purpose:** Captures the primary functional scenarios across both operating personas (`User` vs. `Analyst`) and automated startup corpus ingestion, tying directly to `FR-01`..`FR-07`.
* **Elements:** Actors (`Technical Integration Analyst`, `General Operational User`, `Startup ApplicationRunner`), Use Cases (`UC-01` Ingest OpenAPI, `UC-02` Ingest Markdown, `UC-03` Analyst Query, `UC-04` User Query, `UC-05` Inspect Mermaid Workflow, `UC-06` Verify Citations & OOD Refusal), plus `<<includes>>` and `<<extends>>` relationships.
* **Alternatives Considered:** Merging `User` and `Analyst` into a single generic search actor was rejected because stakeholder interviews (`docs/interviews.md`) showed business operators reject raw JSON payloads while integration engineers require exact schemas (`FR-06`). Interactive admin upload UI (`POST /api/ingest`) was moved to Target Extensions.
* **Link to Implementation:** `SwaggerSplitter.java` (`UC-01`), `DocumentIndexer.java` (`UC-02`), `ChatController.java` + `PromptBuilder.java` (`UC-03`, `UC-04`, `UC-06`), `MermaidPostProcessor.java` + `client/src/components/MermaidDiagram.tsx` (`UC-05`).

---

## 4. Diagram 3 — Component Diagram (Draft / Core PoC)

* **Editable Source:** [`diagrams/sources/component_diagram.mmd`](../diagrams/sources/component_diagram.mmd) | **Export:** [`diagrams/component_diagram.png`](../diagrams/component_diagram.png)

![Component Diagram](../diagrams/component_diagram.png)

* **Purpose:** Decomposes the Spring Boot 3.2.5 backend PoC and early clickable React UI prototype into cohesive subsystems showing dependency direction, Virtual Thread pool isolation, and single-pass query embedding reuse.
* **Elements:** Presentation Tier (`React/Vite UI Prototype`, `Mermaid.js Renderer`), Web Layer (`ChatController`, `SystemController`, `IngestionStartupRunner`), Ingestion Subsystem (`SwaggerSplitter`, `DocumentIndexer`, `WordPieceTokenCounter`), Routing & Retrieval (`LocalIntentRouter`, `RetrievalService`), ML Runtime (`FixedThreadPool`, `OnnxEmbeddingService`), Generation Layer (`PromptBuilder`, `LlmClientOrchestrator`, `MermaidPostProcessor`), Data Tier (`statiq_embeddings`, HNSW index, GIN index).
* **Alternatives Considered:** Separate Spring Boot services for ingestion, search, and chat orchestration were rejected because the solo-developer capstone prioritizes ACID transactions, zero serialization overhead, and simple single-JVM debugging. Calling ONNX directly from Virtual Threads was rejected due to carrier-thread pinning (`ADR-02`).
* **Link to Implementation:** Packages under `src/main/java/io/statiq/` (`api/`, `ingestion/`, `embedding/`, `routing/`, `retrieval/`, `llm/`), `src/main/resources/db/migration/V1__init_statiq_schema.sql`, and early UI prototype in `client/src/`.

---

## 5. Diagram 4 — ER / Database Schema

* **Editable Source:** [`diagrams/sources/er_schema.mmd`](../diagrams/sources/er_schema.mmd) | **Export:** [`diagrams/er_schema.png`](../diagrams/er_schema.png)

![ER Database Schema Diagram](../diagrams/er_schema.png)

* **Purpose:** Documents the unified relational, lexical, and vector schema ensuring ACID co-location and eliminating dual-write drift (`NFR-02`).
* **Elements:** Table `statiq_embeddings` with columns `id` (UUID PK), `source_file` (`VARCHAR(255)`), `doc_type` (`VARCHAR(50)`), `section_path` (`TEXT`), `content` (`TEXT`), `metadata` (`JSONB`), `embedding` (`vector(384)`), generated `STORED` column `tsv` (`tsvector` using `'simple'` config for exact codes), `created_at` (`TIMESTAMPTZ`), and 4 indexes (`idx_statiq_embeddings_embedding_hnsw`, `idx_statiq_embeddings_tsv_gin`, `idx_statiq_embeddings_source_file`, `idx_statiq_embeddings_doc_type`).
* **Alternatives Considered:** Normalized multi-table design separating `documents`, `chunks`, and external vector store collections (e.g., Qdrant/Milvus) was rejected to eliminate cross-store consistency drift and unnecessary join latency on top-K hybrid queries (`ADR-01`). English stemming (`'english'`) was avoided in favor of `'simple'` so exact error codes and identifiers are never mutilated.
* **Link to Implementation:** `src/main/resources/db/migration/V1__init_statiq_schema.sql`, `IngestionService.java`, `RetrievalService.java`, verified by `SystemIntegrationTest.java`.

---

## 6. Diagram 5 — Execution Flow (`Vin → Vout`)

* **Editable Source:** [`diagrams/sources/execution_flow.mmd`](../diagrams/sources/execution_flow.mmd) | **Export:** [`diagrams/execution_flow.png`](../diagrams/execution_flow.png)

![Execution Flow Diagram](../diagrams/execution_flow.png)

* **Purpose:** Provides a high-level 8-stage pipeline view tracing a query from HTTP entry (`Vin`) through deterministic routing, hybrid fusion, LLM generation, post-processing, and synchronous JSON return (`Vout`).
* **Elements:** Stages 1–8 (`ChatController` validate → `LocalIntentRouter` single-pass ONNX + guards → `RetrievalService` parallel `tsvector` + HNSW → RRF `k=60` + domain penalty → `PromptBuilder` persona/citations → `LlmClientOrchestrator` Gemini/Claude → `MermaidPostProcessor` healing → `ChatController` synchronous JSON delivery).
* **Alternatives Considered:** Unfiltered global dense search followed by a CPU cross-encoder reranker and SSE token streaming was rejected because cross-encoders breach the `p95 <= 95 ms` SLA and SSE breaks atomic Mermaid/citation post-processing (`ADR-03`, `ADR-04`).
* **Link to Implementation:** `ChatController.chat(...)` orchestrating stages 1–8 in `src/main/java/io/statiq/api/ChatController.java`.

---

## 7. Diagram 6 — Sequence Diagram (`POST /api/chat`)

* **Editable Source:** [`diagrams/sources/sequence_chat.mmd`](../diagrams/sources/sequence_chat.mmd) | **Export:** [`diagrams/sequence_chat.png`](../diagrams/sequence_chat.png)

![Sequence Diagram POST /api/chat](../diagrams/sequence_chat.png)

* **Purpose:** Specifies the exact runtime message order, parallel retrieval execution, conditional `[INSUFFICIENT_CONTEXT]` early-exit path, and primary-to-fallback LLM failover sequence for `POST /api/chat`.
* **Elements:** 12 participants (`User/Analyst`, `React UI Prototype`, `ChatController`, `LocalIntentRouter`, `OnnxEmbeddingService (FixedThreadPool)`, `RetrievalService`, `PostgreSQL 16`, `PromptBuilder`, `LlmClientOrchestrator`, `Gemini 3.5 Flash-Lite`, `Anthropic Claude`, `MermaidPostProcessor`), `par` block for parallel GIN/HNSW SQL, and two `alt` blocks (empty retrieval refusal; HTTP 429/503/timeout retry + fallback).
* **Alternatives Considered:** Re-computing query embeddings inside both router and retrieval stages (double-embedding) was explicitly rejected to save ~10–15 ms per query. Sequential lexical-then-dense fallback was rejected in favor of parallel RRF fusion for better recall (`ADR-03`).
* **Link to Implementation:** `ChatController.java`, `LocalIntentRouter.java`, `OnnxEmbeddingService.java`, `RetrievalService.java`, `PromptBuilder.java`, `LlmClientOrchestrator.java`, `MermaidPostProcessor.java`, verified by `ChatControllerIntegrationTest.java` and `RetrievalServiceIntegrationTest.java`.

---

## 8. Diagram 7 — Deployment Diagram

* **Editable Source:** [`diagrams/sources/deployment_diagram.mmd`](../diagrams/sources/deployment_diagram.mmd) | **Export:** [`diagrams/deployment_diagram.png`](../diagrams/deployment_diagram.png)

![Deployment Diagram](../diagrams/deployment_diagram.png)

* **Purpose:** Illustrates the physical runtime nodes, network ports, persistent volume, environment-variable secret injection, TLS 1.3 egress, and exact Week 4 vs. Week 10 containerization boundary.
* **Elements:** User Workstation (`React/Vite UI Prototype :5173`), Application Host (`Spring Boot 3.2.5 / Java 21 JVM :8080`, Virtual Threads, `FixedThreadPool`, in-process ONNX, `./documents/`, env vars), Docker Compose (`statiq-postgres` using `pgvector/pgvector:pg16 :5432`, volume `statiq_pgdata`), External Cloud APIs (`Google GenAI API`, `Anthropic Messages API` over TLS 1.3).
* **Alternatives Considered:** Kubernetes / multi-region cloud cluster deployment was explicitly ruled Out-of-Scope (`docs/requirements.md` §1.2) as disproportionate for a 150-hour individual project. Full `backend` + `frontend` `Dockerfile` containerization is intentionally scheduled for **Week 10 (`STATIQ-20`)** once core benchmarks settle.
* **Link to Implementation:** `docker-compose.yml`, `pom.xml`, `src/main/resources/application.properties`, `.env.example`, `client/vite.config.ts`.

---

## 9. Architectural Alignment Matrix (Requirements ↔ Components ↔ Data ↔ ADRs)

| Requirement | Component | Data / Index | ADR / Standard | Verification |
|---|---|---|---|---|
| **FR-01** | `SwaggerSplitter` | `statiq_embeddings` (`OPENAPI`, JSONB) | ISO 42010 Logical | `SwaggerSplitterTest`, `IngestionIntegrationTest` |
| **FR-02** | `DocumentIndexer` | `statiq_embeddings` (`REGULATION_DOC`/`RBAC_MATRIX`) | `ADR-02` | `DocumentIndexerTest` |
| **FR-03** | `LocalIntentRouter` | In-memory 384D anchors + keyword guards | `ADR-03` | `LocalIntentRouterTest` + W9 `N=200` suite |
| **FR-04** | `RetrievalService` | `tsvector` GIN + `pgvector` HNSW (`k=60`) | `ADR-01`, `ADR-03` | `RetrievalServiceIntegrationTest` + W9 250-query suite |
| **FR-05** | `PromptBuilder`, `ChatController` | `[INSUFFICIENT_CONTEXT]`, `sources[]` | `ADR-04` | `ChatControllerIntegrationTest` + W9 50-OOD suite |
| **FR-06** | `PromptBuilder`, `client/` prototype | `mode`: `user` \| `analyst` | `ADR-04` | `ChatControllerIntegrationTest`, `App.test.tsx` |
| **FR-07** | `MermaidPostProcessor`, `MermaidDiagram.tsx` | Mermaid fenced blocks | `ADR-04` | `MermaidPostProcessorTest`, `MermaidDiagram.test.tsx` |
| **FR-08** | `LlmClientOrchestrator` | `gemini-3.5-flash-lite` + Claude fallback | `ADR-04` | `ChatControllerIntegrationTest`, `LlmConfigBindingTest` |
| **NFR-01** | Router + ONNX + PG RRF | Single-pass vector, HNSW + GIN | `ADR-01..03` | W9 Gatling (`C=10`, `p95 <= 95 ms`) |
| **NFR-02** | PostgreSQL 16 + `pgvector` | Single table `statiq_embeddings` | `ADR-01` | `SystemIntegrationTest`, `IngestionIntegrationTest` |
| **NFR-04** | `OnnxEmbeddingService` | Dedicated `FixedThreadPool` | `ADR-02` | `OnnxEmbeddingServiceTest` + W9 JFR audit |
| **NFR-05** | Env injection + TLS 1.3 | `.env` gitignored, placeholders only | ISO 29148 / NFR-05 | `LlmConfigBindingTest` + W10 SAST/secret scan |
