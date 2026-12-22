# AI Usage Log & Academic Integrity Statement (PA1)

## 1. Authorship & Responsibility Declaration

**Project:** StatIQ — Scalable RAG Knowledge Discovery System with Hybrid Semantic Routing for Enterprise Documentation and API Services  
**Author / Student Researcher:** Aldiyar Khassenov (Astana IT University)  
**Academic Supervisor:** Islam Omirzak  
**Milestone:** Pre-Defense 1 (`PA1`)

All core research, problem formulation, architectural design decisions, system trade-offs, stakeholder interviews, and empirical evaluation plans were conceived, authored, and validated by the student (**Aldiyar Khassenov**). Generative AI tools were used strictly in an assistive capacity (consistency auditing, editorial refinement, formatting, and cross-document synchronization) and never replaced independent engineering judgment or primary research.

---

## 2. Structured AI Tool Usage Log (PA1)

| Stage / Task | AI Tool Used | Assistive Purpose | Human Oversight, Verification & Final Ownership |
|---|---|---|---|
| **Requirements & Cross-Document Audit** | Gemini | Cross-checked PA1 documents (`proposal.md`, `requirements.md`, `architecture.md`, `verification_plan.md`, `prototype_ux.md`) for internal contradictions (latency SLA, API response mode, OOD test count, ingestion flow). | Student reviewed every flagged discrepancy, decided on the canonical MVP contracts (synchronous JSON, `p95 <= 95 ms`, 50 OOD prompts, `ApplicationRunner` on `./documents`), and approved all edits. |
| **Editorial Formatting & IEEE Standardization** | AI Coding / Docs Agent | Assisted with Markdown editing, table structuring, converting inline citations from APA `(Author, Year)` to IEEE `[1]..[15]`, and synchronizing schedule/KPI tables across `docs/`. | Student personally verified every bibliographic entry, author list, venue, year, DOI, and URL, and manually reviewed the final Markdown diffs. |
| **Technical Phrasing & Clarity Polish** | Gemini / Docs Agent | Assisted with English academic phrasing and proofreading of translated interview summaries and trade-off rationales. | Student supplied all underlying interview notes, technical rationale, and requirements, removing unverified quantitative claims where raw notes were qualitative. |

---

## 3. Work Executed and Verified Personally by the Student

The following primary engineering, empirical, and academic activities were performed directly and personally by **Aldiyar Khassenov** without AI delegation:

1. **Empirical Stakeholder Interviews (`docs/interviews.md`):** Recruited and conducted 4 real semi-structured interviews (Sep–Oct 2026, 15–20 minutes each) with practicing FinTech and Enterprise IT specialists in Astana/Almaty, analyzed pain points, and separated verified findings from open working assumptions.
2. **Primary Literature & System Verification (`docs/literature_review.md`, `docs/system_comparison.md`):** Selected the 15 sources and manually verified exact author names (e.g., *Jithin James* on RAGAs), publication venues/years (e.g., *Contriever* TMLR 2022, *FrugalGPT* TMLR Dec. 2024), DOIs, arXiv/OpenReview links, and current versions/repositories of compared systems (Dify.ai v1.x, RAGFlow, Swagger UI / Redoc; verified December 2026).
3. **Architecture & MVP Scope Decisions (`docs/architecture.md`, `docs/tech_comparison.md`, `docs/proposal.md`):** Defined the unified PostgreSQL 16 + `pgvector` (HNSW + `tsvector` RRF) model, Java 21 `FixedThreadPool` isolation for in-process ONNX embeddings, two-pass `SwaggerSplitter` cycle-guard design, `LocalIntentRouter` strategy, and MoSCoW MVP boundaries.
4. **Academic Supervision & Project Tracking (`docs/supervisor_feedback.md`, `docs/project_management.md`):** Participated in supervisory reviews with Islam Omirzak, incorporated scope and evaluation feedback into the SRS and verification plan, and maintained task traceability on the StatIQ YouTrack Kanban board (`STATIQ-1`..`STATIQ-11`).

---

## 4. PA2 Structured AI Tool Usage Log (Week 4 — Deadline: 27 December 2026)

| Stage / Task | AI Tool Used | Assistive Purpose | Human Oversight, Verification & Final Ownership |
|---|---|---|---|
| **PA2 Repository Gap Audit** | Gemini / Coding Agent | Read-only audit across branches, `docs/`, `diagrams/`, `src/`, `client/`, and `pom.xml` against the official PA2 rubric (30 points), surfacing diagram drift (SSE/`IngestionController`), missing ADRs/standards check, and missing financial risk columns. | Student reviewed every finding, confirmed the `capstone/pa2` branch strategy from `capstone/pa1`, and approved the migration to `gemini-3.5-flash-lite` and Week 4 PoC/UI-prototype positioning. |
| **PA2 Documentation Structuring** | Gemini / Coding Agent | Assisted in drafting structured Markdown templates for `docs/standards_check.md`, `docs/adr/ADR-01..04`, `docs/poc_report.md`, SRS Product Backlog/RTM, updated `docs/prototype_ux.md`, `docs/verification_plan.md`, and the quantitative/financial Risk Register (`RSK-01`..`RSK-08`). | Student verifies all technical claims against actual Java/SQL/TS source files, validates EMV calculations (`$15/h`, `500 KZT/USD`), and retains sole ownership of all engineering decisions and final submission content. |
| **Diagram Source Synchronization** | Gemini / Coding Agent | Updated 4 Mermaid `.mmd` sources (`system_context`, `use_case`, `component_diagram`, `execution_flow`), drafted 3 new `.mmd` sources (`er_schema`, `sequence_chat`, `deployment_diagram`), and rendered `.png` exports via `mermaid-cli`. | Student visually inspected rendered diagrams for alignment with actual classes (`V1__init_statiq_schema.sql`, `ChatController`, `OnnxEmbeddingService`, `LlmClientOrchestrator`). |
| **Automated Test Verification** | Coding Agent | Executed `.\mvnw.cmd test` (unit suite: 21/21 passed; 4 Testcontainers IT classes flagged pending running Docker daemon) and `npm test` (4/4 Vitest passed), recording exact unfabricated logs in `docs/poc_report.md`. | Student reproduces test runs locally with Docker Desktop enabled before final PA2 Word submission and tagging `pa2`. |

---

## 5. Key Prompts (PA1 & PA2 Compliance Archive)

In accordance with PA2 Section 7 (*"Keep key prompts in the repository (for example docs/ai-log.md)"*), the key prompts used in an assistive capacity are summarized below:

1. **PA1 — Cross-Document Consistency Audit:** *"Audit docs/proposal.md, requirements.md, architecture.md, verification_plan.md, and prototype_ux.md for internal contradictions on API response mode, latency SLA, OOD test count, and ingestion flow. Flag each conflict without inventing numbers."*
2. **PA1 — IEEE Citation Standardization:** *"Convert APA-style inline citations across docs/ into IEEE numeric style [1]..[15] and check table formatting; I will verify every author, venue, year, DOI, and URL manually."*
3. **PA2 — Read-Only Gap Report (11 Rubric Blocks):** *"Act as a read-only technical auditor against the attached PA2 rubric (30 pts). First verify PA1 Single Source of Truth claims against actual code/diagrams; then report [OK/PARTIAL/MISSING] gaps across Git, SRS/Backlog, Standards Check, Diagrams, ADRs, PoC/tests, UX, Verification/Research Protocol, Project Plan/Financial Risk Register, AI Log/Feedback, and Top Gaps (P0/P1/P2)."*
4. **PA2 — Artifact Alignment & Documentation Execution:** *"Execute PA2 P0+P1 updates strictly on branch capstone/pa2 branched from capstone/pa1 (no changes to main, STATIQ-*, or tag pa1; exclude AGENTS.md and .env). Run real backend/frontend tests, record exact results in docs/poc_report.md, update SRS backlog/RTM, create ISO 29148/42010 + RK standards_check.md, sync/create all 7 Mermaid diagrams + PNG exports with 4-point explanations, author 4 ADRs, lock the pre-experiment protocol, build the 150h Sprint Plan + EMV Financial Risk Register, and leave a non-fabricated supervisor feedback template."*
