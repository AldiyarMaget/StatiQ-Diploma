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
