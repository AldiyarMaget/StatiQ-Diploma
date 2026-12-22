# Project Proposal: StatIQ Knowledge Hub

## 1. Project Title
Design and Implementation of a Scalable RAG Knowledge Discovery System with Hybrid Semantic Routing for Enterprise Documentation and API Services

## 2. Team Members
* **Aldiyar Khassenov** Lead Software Engineer (Architecture, Backend Pipeline, Data Storage, Web Client)
*(Individual Project)*

## 3. Supervisor
* **Islam Omirzak** (Senior Lecturer / PhD Candidate, M.Sc.Ed in Computer Science)

---

## 4. Problem Statement
In modern distributed enterprise architectures, critical operational knowledge is divided between two disparate environments:
1. **Enterprise Metadata Catalogs:** Semi-structured narrative regulations, methodology guidelines, and business indicator dictionaries.
2. **Core Data Platforms & Microservice Registries:** Highly structured, nested OpenAPI/Swagger REST contracts and API schemas.

Standard corporate search mechanisms and generic Large Language Model (LLM) interfaces fail in this environment due to three major limitations:
* **Information Fragmentation:** Analysts and developers must manually cross-reference business documentation with technical API contracts located in isolated storage silos.
* **Domain Hallucinations & Parameter Drift:** Generic LLMs lack deterministic domain ground-truth, frequently generating non-existent API parameters, incorrect HTTP endpoints, and hallucinated payload structures.
* **Persona Misalignment:** Existing search tools lack role adaptability; business users are overwhelmed by low-level technical JSON payloads, while engineers struggle to extract exact schema contracts from generic descriptive text.

---

## 5. Target Users & Stakeholders

### 5.1. Target Users (Direct System Consumers)
* **System & Integration Analysts:** Require deterministic, rapid access to OpenAPI endpoint definitions, JSON request/response schemas, and integration parameters without manual inspection of production codebases.
* **Methodology Specialists:** Require verified citations of regulatory documentation, business definitions, and operational workflow guidelines.
* **Core Operational Engineers & Support Staff:** Require clear procedural instructions and structured schema visualizers for rapid issue diagnosis.

### 5.2. Stakeholders (Governance & Academic Oversight)
* **Data Governance & Regulation Owners:** Responsible for accuracy, compliance, and version provenance of enterprise methodologies and reporting rules; require 100% source attribution and zero ungrounded claims.
* **Enterprise / Solution Architects:** Oversee integration standards, infrastructure footprint, and data security boundaries across microservice registries and metadata catalogs.
* **Academic Supervisor (Islam Omirzak):** Provides methodological oversight, evaluates architectural trade-offs, and audits engineering rigor across project milestones.
* **Capstone Examination Committee (Astana IT University):** Evaluates deliverable completeness, empirical validity, reproducibility, and defense readiness across PA1, PA2, and Final Defense.

---

## 6. Aim
To design, implement, and validate **StatIQ** a scalable, enterprise-grade Retrieval-Augmented Generation (RAG) knowledge discovery system featuring hybrid sparse-dense search, intent-based semantic routing, and a role-adaptive web interface for unified exploration of enterprise documentation and API services.

---

## 7. Objectives
1. **Stakeholder Validation:** Conduct structured interviews with 4 industry practitioners across analyst, regulatory, backend, and support personas to formalize domain search pain points and separate verified operational requirements from prior assumptions (100% traceability to SRS FR/NFR).
2. **Hierarchical Ingestion Pipeline:** Implement an automated startup ingestion engine (`ApplicationRunner` scanning `./documents`) capable of parsing OpenAPI 3.0 contracts (`SwaggerSplitter`, 100% endpoint extraction, cyclic `$ref` termination up to depth 10) and Markdown guidelines (`DocumentIndexer`, 0 chunks exceeding 450 WordPiece tokens).
3. **Hybrid Search Architecture:** Develop a PostgreSQL 16 + `pgvector` hybrid retrieval service combining lexical full-text indexing (`tsvector`) and HNSW dense vector proximity search fused via Reciprocal Rank Fusion (`k=60`), achieving **Recall@3 $\ge 90\%$**, **Recall@5 $\ge 95\%$**, **MRR $\ge 0.85$**, and **pre-generation p95 latency $\le 95\text{ ms}$** under 10 concurrent clients.
4. **Semantic Query Routing:** Design an in-process `LocalIntentRouter` using JVM cosine proximity and keyword guards to classify query intents at **$\ge 90\%$ routing accuracy** ($N=200$ balanced prompts) without external LLM calls, and enforce deterministic out-of-domain refusal (`[INSUFFICIENT_CONTEXT]`) at **$\ge 95\%$** across 50 negative prompts.
5. **Role-Adaptive Web Client:** Construct a React + Vite + TypeScript Web GUI supporting dual-role views (`User` vs. `Analyst`, 100% schema/prose role compliance), **100% Source Citation Completeness**, synchronous JSON response delivery, and client-side Mermaid SVG rendering with graceful fallback.
6. **Empirical Benchmarking & Evaluation:** Benchmark StatIQ against a canonical Naive Dense RAG baseline across a curated 250-query evaluation suite, achieving **Parameter Accuracy $\ge 95\%$** (parameter hallucination rate $\le 5\%$) and verifying zero Virtual Thread carrier pinning under sustained load.

---

## 8. Prior-Work Snapshot & Research Question

### 8.1. Prior-Work Snapshot (Pre-CP 2026 / Week 1 Baseline)
* **Completed Prior to / at Week 1 Entry:** Initial problem domain observation, architectural feasibility study (PostgreSQL + `pgvector` vs. standalone vector databases, Java 21 Project Loom isolation for in-process ONNX embeddings), literature scoping, and baseline SRS/C4 structural documentation.
* **Executed Within the 10-Week Capstone (150 Hours):** Formal stakeholder validation and empirical gap closure, full PA1 specification alignment, production backend core (`SwaggerSplitter`, `DocumentIndexer`, `LocalIntentRouter`, `RetrievalService`, `PromptBuilder`, `LLMClientOrchestrator`, `MermaidPostProcessor`), React + Vite dual-role frontend, containerized Docker Compose deployment, and the 250-query empirical benchmark against the Naive Dense RAG baseline.

### 8.2. Research Question, Baseline, and Evaluation Metrics
* **Research Question:** *How effectively can a modular RAG architecture combining AST-preserving OpenAPI decomposition, in-process semantic intent routing (`LocalIntentRouter`), and hybrid sparse-dense Reciprocal Rank Fusion (`tsvector` + `pgvector` HNSW) reduce API parameter drift and improve retrieval precision across heterogeneous Markdown and OpenAPI 3.0 corpora compared to a Naive Dense RAG baseline, while maintaining a CPU-only pre-generation p95 latency $\le 95\text{ ms}$?*
* **Comparative Baseline:** Canonical **Naive Dense RAG** (fixed 512-token sliding-window chunking with 50-token overlap, pure dense vector $k$-NN lookup, no pre-retrieval intent routing, and uniform prompt formatting).
* **Core Evaluation Metrics:**
  * Retrieval quality: `Recall@3 >= 90%`, `Recall@5 >= 95%`, `MRR >= 0.85`.
  * Generation grounding: `Parameter Accuracy >= 95%` (hallucination `<= 5%`), `Citation Completeness = 100%`, `OOD Refusal >= 95%` on 50 negative prompts (`[INSUFFICIENT_CONTEXT]`).
  * Routing & systems performance: `Intent Routing Accuracy >= 90%` ($N=200$), `Pre-generation p95 Latency <= 95 ms` (`C=10`), zero `jdk.VirtualThreadPinned` events.

---

## 9. Expected Outcomes
* **Server-Side Core:** A high-throughput backend service (Java 21 / Spring Boot 3.2.5) orchestrating automated startup document parsing, in-process ONNX vectorization, hybrid RRF search, and synchronous JSON LLM orchestration (`POST /api/chat`, `GET /api/status`, `GET /api/health`).
* **Unified Knowledge Store:** A relational database (PostgreSQL 16 with `pgvector`) ensuring ACID transactional consistency across document chunks, relational metadata, `tsvector` inverted indexes, and 384D HNSW embeddings.
* **Web Client Application:** A web client application (React / Vite + TypeScript) providing dual-role interaction modes (`User` vs. `Analyst`), skeleton shimmer loading, source attribution chips, and client-side Mermaid SVG diagram rendering.
* **Evaluation Report:** Documented benchmark results verifying retrieval accuracy, parameter fidelity, and latency improvements over the Naive Dense RAG baseline.

---

## 10. Project Scope

### In-Scope (MVP Deliverables)
* Automated startup ingestion (`ApplicationRunner` scanning `./documents`) and parsing of Markdown documentation and OpenAPI 3.0 (JSON/YAML) files.
* PostgreSQL 16 with `pgvector` for unified relational, lexical, and vector storage.
* Hybrid search algorithm (PostgreSQL `tsvector` full-text search + HNSW dense vector retrieval with Reciprocal Rank Fusion and Swagger penalization).
* In-process semantic routing (`LocalIntentRouter`) for query classification and silo isolation.
* Synchronous JSON `POST /api/chat` contract with deterministic `[INSUFFICIENT_CONTEXT]` refusal, `MermaidPostProcessor`, and mandatory source citations.
* Web client interface supporting role switching (`User` vs. `Analyst`) and client-side rendering of technical diagrams.
* Reproducible containerized deployment configuration using Docker Compose.

### Out-of-Scope / Target Extensions (Excluded from MVP Stage)
* **Target Extensions (Post-MVP):** Server-Sent Events (SSE) token streaming and on-demand multipart file ingestion (`POST /api/ingest`).
* Processing audio, video, or scanned non-searchable image archives (OCR).
* Multi-region distributed database clustering.
* Direct write-back/mutation operations into external enterprise platforms.

---

## 11. 10-Week Schedule & Effort Breakdown (150 Hours)

The project is executed individually across a 10-week capstone cycle at a sustained pace of 15 hours per week (**150 hours total**), structured across five functional engineering tracks:

| Week | Track Focus | Planned Engineering Deliverables & Milestones | Effort (Hours) |
|---|---|---|---|
| **Week 1** | Discovery & Docs | Stakeholder interviews (4 practitioners), problem statement, proposal charter, YouTrack board setup (`STATIQ-1`, `STATIQ-2`) | 15 |
| **Week 2** | Discovery & Docs | IEEE literature review (15 sources), existing system benchmark, tech trade-off analysis, formal SRS & C4 diagrams (`STATIQ-3`..`STATIQ-7`) | 15 |
| **Week 3** | Discovery & Docs | UX wireframes & API contracts, verification plan, risk register, supervisor review, PA1 compliance alignment (`STATIQ-8`..`STATIQ-11`) | 15 |
| **Week 4** | Ingestion & DB | Java 21 / Spring Boot 3.2.5 core scaffold, Docker Compose (`PostgreSQL 16 + pgvector`), Flyway migrations, HNSW + GIN indexes (`STATIQ-12`) | 15 |
| **Week 5** | Ingestion & DB | Two-pass streaming `SwaggerSplitter` (cycle guard depth $\le 10$), `DocumentIndexer` (`ApplicationRunner` on `./documents`), `FixedThreadPool` ONNX isolation (`STATIQ-13`) | 15 |
| **Week 6** | Hybrid Search & Router | `LocalIntentRouter` (domain anchor cosine similarity + collision-safe keyword guards) and `RetrievalService` parallel `tsvector` + HNSW RRF (`k=60`) (`STATIQ-14`) | 15 |
| **Week 7** | Hybrid Search & Router | `PromptBuilder` (`User`/`Analyst` modes, `[INSUFFICIENT_CONTEXT]`), `LLMClientOrchestrator` (Gemini + fallback), `MermaidPostProcessor`, `POST /api/chat` (`STATIQ-14`) | 15 |
| **Week 8** | Dual-Role Frontend | React + Vite + TypeScript client (`User`/`Analyst` toggle, skeleton loader, source badges, Mermaid SVG rendering + fallback), UI & integration tests (`STATIQ-15`) | 15 |
| **Week 9** | Evaluation & Defense | 250-query IR & generation benchmark vs. Naive Dense RAG baseline, 50-prompt OOD refusal test, Gatling/JFR latency & pinning profiling (`STATIQ-16`..`STATIQ-18`) | 15 |
| **Week 10** | Evaluation & Defense | Clean-environment Docker Compose reproducibility audit, supervisor review log, final thesis & defense deck assembly (`STATIQ-19`, `STATIQ-20`) | 15 |
| **Total** | **All Tracks** | **Complete MVP + Empirical Validation + Defense Package** | **150** |

---

## 12. Verifiable Success Criteria (Week 10)

| Criterion | Target Metric / Threshold | Verification Method |
|---|---|---|
| **OpenAPI Structural Parsing** | 100% endpoint extraction; cyclic `$ref` terminated at depth $\le 10$; 0 `StackOverflowError` | JUnit 5 `SwaggerSplitterTest` on recursive and deeply nested OpenAPI 3.0 contracts |
| **Markdown Chunk Bounding** | 0 chunks $> 450$ WordPiece tokens; 100% breadcrumb hierarchy retained | Automated `DocumentIndexer` integration test on multi-section manuals |
| **Intent Routing Accuracy** | $\ge 90\%$ accuracy across $N=200$ balanced queries without external LLM calls | Automated `LocalIntentRouter` evaluation suite |
| **Retrieval Precision & Recall** | $\text{Recall@3} \ge 90\%$, $\text{Recall@5} \ge 95\%$, $\text{MRR} \ge 0.85$ (vs. Naive Dense RAG) | 250-query ground-truth benchmark harness (`RetrievalService` vs. Dense baseline) |
| **Parameter Fidelity & Citations** | Parameter Accuracy $\ge 95\%$ ($\le 5\%$ drift); Citation Completeness $= 100\%$ | Automated contract schema checker & citation regex audit across grounded queries |
| **Out-of-Domain Refusal** | $\ge 95\%$ `[INSUFFICIENT_CONTEXT]` emission on 50 OOD prompts (`gemini-3.5-flash-lite`, `thinking_level=MINIMAL` + strict `system_instruction`; `temp = 0.0` on Anthropic fallback) | Automated OOD negative prompt regression suite |
| **Dual-Role Compliance** | 0 raw JSON blocks in `User` mode; 100% schema blocks in `Analyst` mode | Cross-mode JSON AST parser check across 30 paired queries + Vitest UI tests |
| **Pre-Generation Latency & Loom** | p95 $\le 95\text{ ms}$ ($C=10$, post-50 warm-up); 0 `jdk.VirtualThreadPinned` events | Gatling load benchmark + JFR / `-Djdk.tracePinnedThreads=full` profiling |
| **Reproducibility** | Clean one-command startup (`docker compose up`) with seeded synthetic corpus | Clean-environment deployment audit (`STATIQ-20`) |