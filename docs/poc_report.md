# Proof of Concept (PoC) Report & Reproducible Runbook: StatIQ Core Engine

| Metadata | Value |
|---|---|
| **Document ID** | `STATIQ-POC-PA2` |
| **Milestone** | PA2 — Project Plan, Requirements and Design (Week 4) |
| **Submission Deadline** | 27 December 2026, 23:59 |
| **Author** | Aldiyar Khassenov (Individual Project, 6B06102 Software Engineering) |
| **PoC Scope** | Backend core vertical slice + early clickable UI prototype (`client/`) |

---

## 1. Purpose & Riskiest Technical Assumptions Validated

In accordance with PA2 objectives (*"the riskiest technical assumption has been tested"*), this Proof of Concept (PoC) validates the four highest-risk architectural mechanisms of the StatIQ platform inside the repository before investing Weeks 5–10 in corpus expansion, full UI completion, and empirical benchmarking:

| # | Technical Risk / Assumption | Why It Is High-Risk | PoC Mitigation & Mechanism Verified | Linked Requirements |
|---|---|---|---|---|
| **1** | **Project Loom Carrier-Thread Pinning with In-Process ONNX JNI** | Java 21 Virtual Threads (`spring.threads.virtual.enabled=true`) can pin OS carrier threads when executing blocking native ONNX Runtime calls, collapsing concurrency under load. | `OnnxEmbeddingService` isolates all JNI inference for `e5-small-v2-q` (384D) inside a dedicated platform `FixedThreadPool` sized to CPU cores (`pool-size=0` → `availableProcessors()`), enforcing asymmetric `query: ` / `passage: ` prefixes. | `NFR-03`, `NFR-04`, `ADR-02` |
| **2** | **Hybrid Sparse-Dense Retrieval Fusion (`pgvector` + `tsvector`)** | Pure dense vector search misses exact alphanumeric codes (`104`, `Draft 010`, HTTP error codes), while pure lexical search misses conceptual queries. Dual-database setups risk sync drift. | Single PostgreSQL 16 + `pgvector` schema (`V1__init_statiq_schema.sql`) with HNSW cosine index + generated `STORED` `tsvector` GIN index. `RetrievalService` merges parallel candidates using Reciprocal Rank Fusion (`k=60`) and domain multipliers (`swagger-penalty=0.45`, `swagger-boost=1.25`, `rbac-boost=1.15`). | `FR-04`, `NFR-01`, `NFR-02`, `ADR-01`, `ADR-03` |
| **3** | **Local Semantic Intent Routing & Single-Pass Embedding** | LLM-based routing adds hundreds of milliseconds and token costs. Keyword-only routing breaks on multi-domain collisions. Re-embedding queries wastes CPU budget. | `LocalIntentRouter` scores incoming queries in JVM memory against 4 pre-computed domain anchor clusters, defers to pure cosine proximity on multi-domain keyword collisions, and passes `RoutingResult.queryEmbedding()` directly to `RetrievalService` (zero double-embedding). | `FR-03`, `NFR-01`, `ADR-03` |
| **4** | **Two-Pass OpenAPI AST Parsing with Cyclic `$ref` Graphs & WordPiece Bounding** | Naive chunking slices JSON schemas apart; recursive `$ref` models trigger `StackOverflowError`; oversized Markdown chunks overflow E5's 512-token limit. | `SwaggerSplitter` parses JSON/YAML specs in two passes, terminates cycles deterministically (`$ref_cycle`), and caps depth at 10. `DocumentIndexer` + `WordPieceTokenCounter` split Markdown by headers and enforce a `<= 450` WordPiece token ceiling with breadcrumb inheritance. | `FR-01`, `FR-02`, `NFR-03`, `NFR-06` |

> **Week 4 Scope Positioning:**  
> * The **Spring Boot backend (`src/main/java/io/statiq/**`)** is delivered as a **working core PoC / initial vertical slice** with automated unit and Testcontainers integration tests running against a 4-file synthetic corpus (`./documents/`).  
> * The **React/Vite web app (`client/`)** is strictly an **early clickable UI prototype (mockup)** verifying core interaction scenarios (`User Mode`, `Analyst Mode`, `OOD Refusal` card, Mermaid SVG fallback). Full UI polish, error state hardening, responsive layouts, and end-to-end integration remain scheduled for **Sprint 3 (Weeks 7–8)**.  
> * Expanding the corpus (from 4 PoC files / 11 OpenAPI ops to 85 ops / >140 pp Markdown / 250 queries / 50 OOD prompts), benchmarking against Naive Dense RAG, Gatling/JFR load audits, and full multi-container Docker packaging are scheduled for **Weeks 5–10**.

---

## 2. PoC Architecture & Component Inventory

### 2.1. Core Backend Components (`src/main/java/io/statiq/`)
* **Embedding & Loom Isolation:** `EmbeddingConfiguration.java`, `EmbeddingInputType.java`, `EmbeddingProperties.java`, `OnnxEmbeddingService.java`
* **Ingestion Pipeline (`ApplicationRunner`):** `IngestionStartupRunner.java`, `IngestionService.java`, `SwaggerSplitter.java`, `DocumentIndexer.java`, `WordPieceTokenCounter.java`, `IngestedChunk.java`, `IngestionProperties.java`
* **Routing & Hybrid Retrieval:** `LocalIntentRouter.java`, `RoutingResult.java`, `UserIntent.java`, `RetrievalService.java`, `RetrievalResult.java`, `RetrievedChunk.java`, `RetrievalProperties.java`
* **LLM Orchestration & Post-Processing:** `PromptBuilder.java`, `LlmClientOrchestrator.java`, `GeminiLlmClient.java`, `AnthropicFallbackLlmClient.java`, `LlmProperties.java`, `MermaidPostProcessor.java`
* **REST API (Synchronous JSON):** `ChatController.java` (`POST /api/chat`), `SystemController.java` (`GET /api/health`, `GET /api/status`), DTO records (`ChatRequest`, `ChatResponse`, `ChatErrorResponse`, `HealthResponse`, `SystemStatusResponse`)
* **Database Schema:** `src/main/resources/db/migration/V1__init_statiq_schema.sql` (`pgvector` extension, `statiq_embeddings` table, HNSW + GIN + B-tree indexes)
* **PoC Synthetic Corpus (`documents/`):** `core-regulations.md` (8,029 B), `ROLES.md` (2,970 B), `reporting-gateway-api.yaml` (15,328 B, 7 ops), `enterprise-api-spec.json` (11,442 B, 4 ops)

### 2.2. Automated Test Inventory (37 Backend `@Test` + 4 Frontend Vitest)

| Tier | Test File | `# Tests` | Requires Docker? | Primary Verification Scope |
|---|---|---|---|---|
| **Backend Unit** | `src/test/java/io/statiq/embedding/OnnxEmbeddingServiceTest.java` | 3 | No | Platform-thread isolation from Virtual Threads, E5 prefixes, 384D vectors |
| **Backend Unit** | `src/test/java/io/statiq/ingestion/DocumentIndexerTest.java` | 4 | No | Native WordPiece tokenizer, header split, `<= 450` token ceiling, fallback |
| **Backend Unit** | `src/test/java/io/statiq/ingestion/SwaggerSplitterTest.java` | 4 | No | Atomic JSON/YAML ops, 7-level DTO chain, cyclic `$ref` termination, depth cap 10 |
| **Backend Unit** | `src/test/java/io/statiq/llm/LlmConfigBindingTest.java` | 2 | No | `.env` config binding, quoted key parsing & placeholder rejection |
| **Backend Unit** | `src/test/java/io/statiq/llm/MermaidPostProcessorTest.java` | 4 | No | Glued syntax healing, header guard, invalid diagram downgrade, trailing fence |
| **Backend Unit** | `src/test/java/io/statiq/routing/LocalIntentRouterTest.java` | 4 | No | Real ONNX 4-intent routing, keyword collision cosine tie-break, single-pass embed |
| **Backend Integration** | `src/test/java/io/statiq/SystemIntegrationTest.java` | 5 | **Yes** (`pgvector:pg16`) | Flyway schema/indexes, `/api/health`, `/api/status`, pooled embedding bean |
| **Backend Integration** | `src/test/java/io/statiq/ingestion/IngestionIntegrationTest.java` | 1 | **Yes** (`pgvector:pg16`) | Idempotent startup `ApplicationRunner` ingestion of `./documents` |
| **Backend Integration** | `src/test/java/io/statiq/retrieval/RetrievalServiceIntegrationTest.java` | 4 | **Yes** (`pgvector:pg16`) | Hybrid RRF search (`104`, `Draft 010`), Swagger penalty/boost, no double-embed |
| **Backend Integration** | `src/test/java/io/statiq/api/ChatControllerIntegrationTest.java` | 6 | **Yes** (`pgvector:pg16`) | `User`/`Analyst` formatting, `[INSUFFICIENT_CONTEXT]`, `messages`/`history`, retry/failover/503 |
| **Frontend Prototype** | `client/src/__tests__/App.test.tsx` | 2 | No | Role toggle (`user`/`analyst`) in `POST /api/chat`, refusal card & history filter |
| **Frontend Prototype** | `client/src/__tests__/MermaidDiagram.test.tsx` | 2 | No | Mermaid SVG rendering (`startOnLoad=false`), graceful code fallback on syntax error |
| **Total** | **12 test files (10 Java + 2 Vitest)** | **41** *(21 unit + 16 IT + 4 UI)* | — | Verified inventory directly from `src/test/java` and `client/src/__tests__` |

*(Note: Early project notes briefly approximated backend test count as 38; exact automated inspection of `@Test` annotations confirms **37 backend tests** — 21 unit + 16 Testcontainers integration — plus **4 frontend Vitest tests** = **41 total tests**.)*

---

## 3. Reproducible Runbook

Run all commands from the repository root (`StatiQ-Diploma/`). Ensure **Java 21+** and **Node.js 18+** are installed; **Docker Desktop** is required for PostgreSQL `pgvector` and the 4 `@Testcontainers` integration suites.

```powershell
# 1. Start PostgreSQL 16 + pgvector container (for runtime / manual testing)
docker compose up -d

# 2. Run backend unit tests only (no Docker daemon required)
.\mvnw.cmd test "-Dtest=SwaggerSplitterTest,DocumentIndexerTest,OnnxEmbeddingServiceTest,LocalIntentRouterTest,MermaidPostProcessorTest,LlmConfigBindingTest"

# 3. Run ALL backend unit + Testcontainers integration tests (requires running Docker daemon)
.\mvnw.cmd test

# 4. Run early UI prototype tests (Vitest + jsdom)
Push-Location client; npm test; Pop-Location

# 5. Optional: start backend & UI prototype locally (supply GEMINI_API_KEY via environment/.env)
.\mvnw.cmd spring-boot:run
Push-Location client; npm run dev; Pop-Location
```

---

## 4. Actual Test Execution Results (21 December 2026, Branch `capstone/pa2`)

### 4.1. Environment Check & Summary
* **Branch:** `capstone/pa2` (created from `capstone/pa1`)
* **Java:** `21.0.10` (`maven.compiler.release=21`)
* **Docker & Containers:** Docker Desktop `29.2.1` (running), Testcontainers `1.21.4`, PostgreSQL `16.16` (`pgvector/pgvector:pg16`)
* **Overall Result:** **`37/37` backend + `4/4` frontend = `41/41` passed** (`0` failures, `0` errors, `0` skipped; `BUILD SUCCESS`)

### 4.2. Backend Unit Tests (`.\mvnw.cmd test -Dtest=...`)
* **Command Status:** `BUILD SUCCESS` (exit code `0`)
* **Total Duration:** `12.347 s`
* **Summary:** `Tests run: 21, Failures: 0, Errors: 0, Skipped: 0`

| Test Class | Run | Failures | Errors | Skipped | Time |
|---|---:|---:|---:|---:|---:|
| `io.statiq.embedding.OnnxEmbeddingServiceTest` | 3 | 0 | 0 | 0 | 1.397 s |
| `io.statiq.ingestion.DocumentIndexerTest` | 4 | 0 | 0 | 0 | 1.536 s |
| `io.statiq.ingestion.SwaggerSplitterTest` | 4 | 0 | 0 | 0 | 0.578 s |
| `io.statiq.llm.LlmConfigBindingTest` | 2 | 0 | 0 | 0 | 0.786 s |
| `io.statiq.llm.MermaidPostProcessorTest` | 4 | 0 | 0 | 0 | 0.040 s |
| `io.statiq.routing.LocalIntentRouterTest` | 4 | 0 | 0 | 0 | 2.774 s |

### 4.3. Backend Integration Tests (`@Testcontainers`, `pgvector/pgvector:pg16`)
* **Command Status:** `BUILD SUCCESS` (exit code `0`; `SystemIntegrationTest` run total time: `39.240 s`)
* **Summary:** `Tests run: 16, Failures: 0, Errors: 0, Skipped: 0`

| Test Class | Run | Failures | Errors | Skipped | Time |
|---|---:|---:|---:|---:|---:|
| `io.statiq.api.ChatControllerIntegrationTest` | 6 | 0 | 0 | 0 | 53.77 s |
| `io.statiq.ingestion.IngestionIntegrationTest` | 1 | 0 | 0 | 0 | 26.93 s |
| `io.statiq.retrieval.RetrievalServiceIntegrationTest` | 4 | 0 | 0 | 0 | 22.99 s |
| `io.statiq.SystemIntegrationTest` | 5 | 0 | 0 | 0 | 29.21 s |

**Observed Runtime Startup Parameters (from Maven logs):**
* **LLM:** `model=gemini-3.5-flash-lite`
* **Embeddings:** `model=e5-small-v2-q` (`dimension=384`, `4 platform threads`)
* **Semantic Router:** `LocalIntentRouter` (`4 anchor clusters`)
* **Schema Migration:** `Flyway v1`
* **Indexed Corpus:** `4 documents / 24 segments indexed`

### 4.4. Frontend Clickable UI Prototype Tests (`cd client && npm test`)
* **Command Status:** Passed (exit code `0`)
* **Test Runner:** Vitest `v2.1.9`
* **Total Duration:** `22.44 s`
* **Summary:** `Test Files  2 passed (2) | Tests  4 passed (4)`

| Test File | Passed | Time |
|---|---:|---:|
| `src/__tests__/MermaidDiagram.test.tsx` | 2 / 2 | 241 ms |
| `src/__tests__/App.test.tsx` | 2 / 2 | 2,084 ms |

---

## 5. Known Limitations & Remaining Work (Weeks 5–10)

1. **Corpus Scale:** Current PoC corpus has 4 synthetic files (11 OpenAPI ops). Expanding to the full 85-operation / >140-page Markdown / 250-query / 50-OOD benchmark testbed is planned in Sprint 2–3 (`STATIQ-13`, `STATIQ-16`).
2. **Gemini 3.5 Flash-Lite Request Parameters:** `LlmProperties` and `application.properties` already default to `gemini-3.5-flash-lite`; Sprint 2 (`STATIQ-14`) will align `GeminiLlmClient` to pass `thinking_level=MINIMAL` with a frozen `system_instruction` and restrict `temperature=0.0` solely to `AnthropicFallbackLlmClient`.
3. **UI Prototype Maturity:** `client/` validates key flows only; full MVP UI polish, error states, responsiveness, and E2E integration are scheduled for Sprint 3 (`STATIQ-15`, Weeks 7–8).
4. **Performance & Load Verification:** Latency `p95 <= 95 ms` (`C=10`), JFR zero-pinning audit, and Naive Dense RAG baseline comparison are scheduled for Sprint 4 (`STATIQ-17`, `STATIQ-18`, Week 9).
5. **Multi-Container Docker Compose:** `docker-compose.yml` currently containerizes `pgvector/pgvector:pg16` only; backend and frontend `Dockerfile` packaging is scheduled for Week 10 (`STATIQ-20`).
