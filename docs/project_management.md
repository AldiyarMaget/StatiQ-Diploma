# Project Management, Milestone Roadmap, and Risk Governance: StatIQ Platform

## 1. Introduction & Governance Framework

The delivery of the **StatIQ platform** follows an empirical, trace-driven software engineering process. To satisfy the pre-defense evaluation rubric (*"A Git repository, a YouTrack project, allocation of responsibilities, project milestones, risks, and dependencies; whether project activities are traceable and the next steps are clearly defined"*), this document formalizes:
1. **Repository Topology & Version Control Governance:** Branching strategy, commit message specifications, Pull Request lifecycle, and release tagging rules.
2. **Issue Tracking Architecture (YouTrack Cloud):** Board mechanics, ticket lifecycle states, estimation, and bidirectional commit traceability.
3. **Resource & Responsibility Allocation:** RACI matrix mapping the solo software engineer's functional specializations alongside academic supervision.
4. **Milestone Schedule & Critical Path Dependencies:** Sequential phase roadmap showing how the 11 baseline components establish Pre-Defense 1, transitioning toward subsequent stages.
5. **Project Risk Register & Contingency Playbooks:** Multi-dimensional risk scoring with concrete architectural and operational mitigation strategies.

---

## 2. Version Control Governance (Git Baseline)

The project enforces structured Git workflows to ensure commit progression cannot be misrepresented through single-day code dumps (strict adherence to course regulations).

### 2.1. Branching Strategy (Feature-Branch Workflow)
* **`main`:** Production-grade, peer-reviewed baseline. Direct commits are restricted. All contributions must merge through Pull Requests.
* **`STATIQ-{ID}-{feature-name}`:** Dedicated task branches branched exclusively from updated `main` (e.g., `STATIQ-10-project-management`).
* **Release Tags:** Semantic release tags mark defense evaluation checkpoints per university guidelines:
  * `pre-defense-1` (Analysis, design, requirements, and architecture baseline).
  * `pre-defense-2` (Core implementation, integration tests, and initial benchmarks).
  * `final-defense` (Validated production system and empirical thesis evaluation).

### 2.2. Commit Message Standard
Every commit message must begin with the corresponding YouTrack task prefix:
```
STATIQ-{ID}: {Imperative Verb} {Clear Description of Incremental Deliverable}

Example:
STATIQ-10: Establish risk register, project milestones, and Git governance
```

### 2.3. Traceability Chain

```mermaid
flowchart LR
    A["YouTrack Ticket"] --> B["Feature Branch"]
    B --> C["Structured Commits"]
    C --> D["GitHub Pull Request"]
    D --> E["Main Merge"]
    E --> F["YouTrack Resolved & Closed"]

    classDef default fill:#1e293b,stroke:#3b82f6,stroke-width:1.5px,color:#f8fafc;
    classDef highlight fill:#1e3a5f,stroke:#60a5fa,stroke-width:2px,color:#ffffff;
    class A,F highlight;
```
Each Pull Request description must explicitly reference the originating YouTrack issue, detail the functional delta, and document verification evidence prior to merging.

---

## 3. Issue Tracker Configuration (YouTrack Cloud)

Project management operations are hosted on YouTrack Cloud under an accessible project space:
* **Tracker Instance:** Project STATIQ on YouTrack Cloud
* **Project ID:** `STATIQ`
* **Board Paradigm:** Agile Kanban Board (Continuous flow with Work-In-Progress constraints).

### 3.1. Issue Lifecycle States
| Workflow State | Entry Criteria | Exit Criteria |
|---|---|---|
| **Queue (Backlog)** | Task formulated with title, background, and Acceptance Criteria. | Developer assigns priority and pulls ticket to active development. |
| **Development (In Progress)** | Dedicated Git feature branch checked out locally. | Code/document complete, all unit tests passing locally. |
| **Review / Pull Request** | GitHub Pull Request opened with verification checklist. | Code review completed; PR merged into `main`. |
| **Testing / Verification** | Automated CI pipeline passes; acceptance criteria verified. | Empirical criteria or documentation structure validated. |
| **Done (Resolved)** | PR merged, branch deleted, verification evidence attached. | Issue closed; tracked in milestone progress. |

### 3.2. Work Breakdown Structure (WBS) & Task Mapping
The scope for the current Pre-Defense 1 baseline is decomposed into 11 foundational tasks mapped across 7 core Work Packages:

```mermaid
mindmap
  root((STATIQ Root Project<br/>Pre-Defense 1 Scope))
    WP-01: Problem Discovery & Scope Definition
      STATIQ-1: Define project proposal and engineering scope
      STATIQ-2: Conduct user interviews and gather empirical evidence
    WP-02: Academic Foundation & Benchmarking
      STATIQ-3: Perform critical literature review and research synthesis
      STATIQ-4: Perform comparative benchmark of existing systems
      STATIQ-5: Conduct architectural trade-off analysis and tech comparison
    WP-03: System Specifications & Architecture
      STATIQ-6: Formalize functional and non-functional requirements
      STATIQ-7: Design system architecture models and structural diagrams
    WP-04: Interaction Modeling & Prototyping
      STATIQ-8: Prepare UI mockups and validate interactive user scenarios
    WP-05: Verification Architecture & Quality Plan
      STATIQ-9: Define verification, testing, and empirical evaluation methodology
    WP-06: Project Management & Risk Governance
      STATIQ-10: Establish project milestones, dependency mapping, and risk register
    WP-07: Academic Supervision & Alignment
      STATIQ-11: Record academic supervisor feedback and revision plan
```

### 3.3. Full Project Task Board Status (`STATIQ-1` .. `STATIQ-20`, Week 4 Baseline)

All project deliverables are tracked on the [StatIQ YouTrack Kanban Board](https://aldiyar.youtrack.cloud/projects/STATIQ) and mapped to dedicated feature branches and Pull Requests. Statuses below reflect the **Week 4 (PA2)** checkpoint honestly: backend PoC modules are verified as initial vertical slices, `client/` is an **early clickable UI prototype**, and remaining hardening, corpus expansion, benchmarking, and packaging are planned across Weeks 5–10.

| Issue ID | Task Title | Priority | Owner | Effort (h) | Status (Week 4) | Deliverable / Artifact |
|---|---|---|---|---:|---|---|
| **STATIQ-1** | Define project proposal and engineering scope | High | AK | 6 | **Done** | `docs/proposal.md` |
| **STATIQ-2** | Conduct user interviews and gather empirical evidence | High | AK | 7 | **Done** | `docs/interviews.md` |
| **STATIQ-3** | Perform critical literature review (15 IEEE sources) | High | AK | 7 | **Done** | `docs/literature_review.md` |
| **STATIQ-4** | Comparative benchmark of existing systems | Medium | AK | 4 | **Done** | `docs/system_comparison.md` |
| **STATIQ-5** | Technology trade-off analysis & runtime constraints | Medium | AK | 4 | **Done** | `docs/tech_comparison.md` |
| **STATIQ-6** | Formalize SRS (FR/NFR, MoSCoW, backlog, RTM) | High | AK | 5 | **Done** | `docs/requirements.md` |
| **STATIQ-7** | Design architecture models & 7 structural diagrams | High | AK | 4 | **Done** | `docs/architecture.md`, `diagrams/` |
| **STATIQ-8** | Prepare UX wireframes & API contracts | Medium | AK | 3 | **Done** | `docs/prototype_ux.md` |
| **STATIQ-9** | Define verification plan & evaluation methodology | High | AK | 2 | **Done** | `docs/verification_plan.md` |
| **STATIQ-10** | Establish roadmap, effort estimates & risk register | High | AK | 2 | **Done** | `docs/project_management.md` |
| **STATIQ-11** | Record academic supervisor feedback & revision log | Medium | AK / IO | 1 | **Done** | `docs/supervisor_feedback.md` |
| **STATIQ-12** | Core PoC scaffold (DB/Flyway/ONNX pool) + PA2 design package (Standards, ADRs, PoC report, Risk Register) | **Critical** | AK | 15 | **Done** | `V1__init_statiq_schema.sql`, `OnnxEmbeddingService`, `docs/adr/`, `docs/standards_check.md`, `docs/poc_report.md` |
| **STATIQ-13** | Ingestion hardening (`SwaggerSplitter`, `DocumentIndexer`) & corpus expansion (85 OpenAPI ops, >140 pp MD) | **Critical** | AK | 15 | **Done** *(PoC baseline; W5 expansion)* | `SwaggerSplitter`, `DocumentIndexer`, expanded `./documents/` |
| **STATIQ-14** | Hybrid RRF / `LocalIntentRouter` tuning & `gemini-3.5-flash-lite` (`thinking_level=MINIMAL`) / failover hardening | **Critical** | AK | 15 | **Done** *(PoC baseline; W6 tuning)* | `LocalIntentRouter`, `RetrievalService`, `LlmClientOrchestrator` |
| **STATIQ-15** | Full React/Vite MVP UI (evolved from early clickable prototype: errors, responsiveness, E2E integration, tests) | **High** | AK | 18 | **Done** *(UI prototype; W7–W8 polish)* | `client/` full MVP & Vitest suite |
| **STATIQ-16** | Curate & SHA-256 lock 250-query + 50-OOD ground-truth benchmark dataset | **Critical** | AK | 12 | **In Progress** | Evaluation JSONL manifest |
| **STATIQ-17** | Run empirical benchmark vs. Naive Dense RAG baseline + paired bootstrap / McNemar tests | **Critical** | AK | 10 | **To Do** | Empirical Benchmark Report |
| **STATIQ-18** | Gatling load test (`C=10`, `p95 <= 95 ms`), VisualVM heap & JFR zero-pinning audit | **High** | AK | 6 | **To Do** | Gatling & JFR Profiling Logs |
| **STATIQ-19** | Bi-weekly supervisor reviews, thesis write-up & defense presentation | **High** | AK / IO | 8 | **To Do** | Final Thesis & Defense Deck |
| **STATIQ-20** | Full multi-container Docker Compose packaging, clean-env audit & SAST/secret scan | **High** | AK | 6 | **To Do** | `Dockerfile`s, `docker-compose.yml`, Audit Log |
| **Total** | **All Project Tasks (Weeks 1–10)** | — | — | **150** | — | — |

*(Note: YouTrack board screenshot below reflects the current Week 4 PA2 board state: `STATIQ-1..15` Done, `STATIQ-16` In Progress, `STATIQ-17..20` To Do.)*

![YouTrack Board](assets/youtrack_board.png)

---

## 4. Resource Allocation & Responsibility Matrix (RACI)

While executed as an individual diploma project (Solo Developer), the engineering workflow distinguishes functional specializations to maintain clear operational boundaries with academic supervision.

* **AK:** Aldiyar Khassenov (Lead Software Engineer / Student Researcher)
* **IO:** Islam Omirzak (Academic Supervisor / Senior Lecturer / PhD Candidate)
* **EC:** Examination Committee (Astana IT University Evaluation Board)

| Project Activity / Deliverable | AK (Architecture & Core) | AK (QA & Integration) | IO (Supervisor) | EC (Committee) |
|---|---|---|---|---|
| Problem Statement & Proposal Formulation | **A / R** | C | C | I |
| Literature Review & Prior Art Synthesis | **A / R** | C | C | I |
| System Requirements Formalization (SRS) | **A / R** | R | C | I |
| Architecture & Structural Diagramming | **A / R** | C | C | I |
| OpenAPI AST Ingestion & Parser Implementation | **A / R** | R | I | I |
| Hybrid Sparse-Dense Search & Semantic Router | **A / R** | R | I | I |
| React Web Client & Diagram Visualization | **A / R** | R | I | I |
| Empirical Benchmarking (MRR, Recall@K, Latency) | R | **A / R** | C | I |
| Git Hygiene, Traceability & YouTrack Audits | **A / R** | R | C | I |
| Supervisor Academic Reviews & Revision Audits | R | R | **A** | I |
| Pre-Defense 1 Evaluation & Deliverables Review | I | I | C | **A** |
| Final Defense Evaluation & Grading | I | I | C | **A** |

*Legend: R = Responsible (executes task); A = Accountable (final decision/ownership); C = Consulted (provides feedback); I = Informed (notified of results).*

---

## 5. Project Milestones, Roadmap & Critical Path Dependencies

The project lifecycle is organized into three sequential academic checkpoints corresponding to official Git release tags.

### 5.1. Sequential Milestone Roadmap (PA1 → PA2 → Final Defense)

```mermaid
flowchart LR
    M1["<b>Milestone M1: PA1 (Week 3)</b><br/>Problem Definition & Related Work<br/>Git Tag: <code>pa1</code>"]
    M2["<b>Milestone M2: PA2 (Week 4)</b><br/>Design Review, Plan & Core PoC<br/>Deadline: 27 Dec 2026 | Tag: <code>pa2</code>"]
    S2["<b>Sprint 2 (Weeks 5-6)</b><br/>Corpus Expansion & Core Hardening"]
    S3["<b>Sprint 3 (Weeks 7-8)</b><br/>Full MVP UI & 250-Query Dataset"]
    S4["<b>Sprint 4 (Weeks 9-10)</b><br/>Benchmarks, Docker & Defense"]
    M3["<b>Milestone M3: Final Defense (Week 10)</b><br/>Git Tag: <code>final-defense</code>"]

    M1 --> M2 --> S2 --> S3 --> S4 --> M3

    classDef milestone fill:#0f172a,stroke:#3b82f6,stroke-width:2px,color:#f8fafc;
    class M1,M2,M3 milestone;
```

* **Milestone M1: PA1 (Tag: `pa1`, completed Week 3)** — Proposal, interviews, literature review, system/tech comparisons, initial SRS/architecture/verification baselines (`STATIQ-1`..`STATIQ-11`).
* **Milestone M2: PA2 (Tag: `pa2`, Week 4 — deadline 27 December 2026, 23:59)** — Updated SRS + Product Backlog + RTM, Standards Check (`ISO/IEC/IEEE 29148:2018` and `ISO/IEC/IEEE 42010:2022`), 7 synced diagrams, 4 ADRs, verified core PoC with automated tests (`docs/poc_report.md`), early clickable UI prototype, Sprint Plan Weeks 5–10, and quantitative/financial Risk Register (`STATIQ-12`).
* **Milestone M3: Final Defense (Tag: `final-defense`, Week 10)** — Expanded synthetic corpus, full MVP UI, empirical 250-query + 50-OOD benchmark vs. Naive Dense RAG baseline with statistical tests, Gatling/JFR audit, multi-container Docker Compose deployment, and finalized thesis (`STATIQ-13`..`STATIQ-20`).

### 5.2. Dependency Network (Weeks 1–10: PA1 → PA2 → Final Defense)

```mermaid
flowchart TD
    subgraph PA1["Phase 1: PA1 Baseline (Weeks 1-3, 45h)"]
        S1["STATIQ-1..5: Discovery & Reviews (28h)"]
        S6["STATIQ-6..8: SRS, Arch, UX (12h)"]
        S9["STATIQ-9..11: Plan, Risks, Feedback (5h)"]
        S1 --> S6 --> S9
    end

    M1["<b>M1: PA1 Baseline (tag: pa1)</b>"]
    S12["<b>STATIQ-12 (W4, 15h):</b><br/>Core PoC + PA2 Design, ADRs,<br/>Standards Check & Financial Risks"]
    M2["<b>M2: PA2 Design Review (tag: pa2)</b>"]

    subgraph Sprint2["Sprint 2 (Weeks 5-6, 30h)"]
        S13["STATIQ-13 (W5, 15h):<br/>Ingestion Hardening &<br/>85-op / 140pp Corpus"]
        S14["STATIQ-14 (W6, 15h):<br/>RRF/Router Tuning &<br/>Gemini 3.5 Flash-Lite Failover"]
    end

    subgraph Sprint3["Sprint 3 (Weeks 7-8, 30h)"]
        S15["STATIQ-15 (W7-W8, 18h):<br/>Full MVP UI from<br/>Early Clickable Prototype"]
        S16["STATIQ-16 (W8, 12h):<br/>250-Query + 50-OOD Dataset<br/>& SHA-256 Ground-Truth Lock"]
    end

    subgraph Sprint4["Sprint 4 (Weeks 9-10, 30h)"]
        S17["STATIQ-17 (W9, 10h):<br/>Benchmark vs. Naive Dense RAG<br/>(Bootstrap / McNemar)"]
        S18["STATIQ-18 (W9, 6h):<br/>Gatling C=10, Heap &<br/>JFR Zero-Pinning Audit"]
        S19["STATIQ-19 (W10, 8h):<br/>Supervisor Reviews,<br/>Thesis & Defense Deck"]
        S20["STATIQ-20 (W10, 6h):<br/>Multi-Container Docker Compose,<br/>Clean-Env & Secret Audit"]
    end

    M3["<b>M3: Final Defense (tag: final-defense)</b>"]

    S9 --> M1 --> S12 --> M2
    M2 --> S13
    S13 --> S14
    S14 --> S15
    S13 --> S16
    S14 --> S16
    S16 --> S17
    S14 --> S18
    S15 --> S20
    S17 --> S19
    S18 --> S19
    S17 --> S20
    S18 --> S20
    S19 --> M3
    S20 --> M3

    classDef milestoneNode fill:#0f172a,stroke:#38bdf8,stroke-width:2px,color:#ffffff;
    class M1,M2,M3 milestoneNode;
```

### 5.3. Effort Estimate per Major Task (150-Hour Budget Summary)

| Phase / Track | Tasks Covered | Planned Hours | Share (%) |
|---|---|---:|---:|
| **PA1 — Discovery, Literature & Initial Baselines (W1–W3)** | `STATIQ-1` (6h), `STATIQ-2` (7h), `STATIQ-3` (7h), `STATIQ-4` (4h), `STATIQ-5` (4h), `STATIQ-6` (5h), `STATIQ-7` (4h), `STATIQ-8` (3h), `STATIQ-9` (2h), `STATIQ-10` (2h), `STATIQ-11` (1h) | **45** | 30.0% |
| **PA2 — Core PoC & Design Review Package (W4)** | `STATIQ-12`: DB/Flyway PoC (6h), ONNX/FixedThreadPool PoC (5h), PA2 Design/ADR/Standards/Risk Package (4h) | **15** | 10.0% |
| **Sprint 2 — Corpus Expansion & Backend Hardening (W5–W6)** | `STATIQ-13` (15h), `STATIQ-14` (15h) | **30** | 20.0% |
| **Sprint 3 — Full MVP UI & Evaluation Dataset (W7–W8)** | `STATIQ-15` (18h), `STATIQ-16` (12h) | **30** | 20.0% |
| **Sprint 4 — Benchmarking, Docker & Defense (W9–W10)** | `STATIQ-17` (10h), `STATIQ-18` (6h), `STATIQ-19` (8h), `STATIQ-20` (6h) | **30** | 20.0% |
| **Total Capstone Effort** | **`STATIQ-1` .. `STATIQ-20` (Weeks 1–10 × 15 h/week)** | **150** | **100.0%** |

### 5.4. Sprint Plan for Remaining Weeks (Weeks 5–10, 90 Hours)

| Sprint & Window | Effort | Sprint Goal | Tasks & Key Deliverables | Definition of Done (Exit Criteria) |
|---|---:|---|---|---|
| **Sprint 2: Weeks 5–6** | 30 h | Scale corpus from 4 PoC files to benchmark size and harden backend routing/LLM integration. | * `STATIQ-13` (15 h): Harden `SwaggerSplitter`/`DocumentIndexer` + expand synthetic corpus to **85 OpenAPI ops** and **>140 pp Markdown**.<br/>* `STATIQ-14` (15 h): Tune `LocalIntentRouter` anchors & RRF weights; align `GeminiLlmClient` to `gemini-3.5-flash-lite` (`thinking_level=MINIMAL` + frozen `system_instruction`, `temp=0.0` only on Anthropic fallback). | 100% ingestion of expanded corpus with zero `StackOverflowError` and zero chunks `>450` tokens; 37/37 backend unit + Testcontainers tests passing on Docker. |
| **Sprint 3: Weeks 7–8** | 30 h | Graduate `client/` from early clickable prototype to full MVP UI and lock the evaluation dataset. | * `STATIQ-15` (18 h): Complete responsive UI polish, graceful LLM failover/503 error banners, skeleton loaders, Mermaid zoom/fallback, and full backend E2E integration + expanded Vitest suite.<br/>* `STATIQ-16` (12 h): Author, review, and SHA-256 lock the **250-query suite** (`50` alphanumeric + `75` API + `75` regulatory + `50` OOD). | Full UI scenarios verified live against Spring Boot; `npm run build` & `npm test` green; frozen JSONL evaluation manifest committed prior to experiments. |
| **Sprint 4: Weeks 9–10** | 30 h | Execute locked empirical evaluation, containerize entire stack, and deliver final thesis/defense. | * `STATIQ-17` (10 h): Benchmark StatIQ vs. Naive Dense RAG baseline; compute MRR, Recall@K, $A_p$, $T_{ood}$, paired bootstrap & McNemar $p$-values.<br/>* `STATIQ-18` (6 h): Run Gatling (`C=10`, 50 warm-up + 500 queries), VisualVM heap profile, and JFR `jdk.VirtualThreadPinned` audit.<br/>* `STATIQ-19` (8 h): Final supervisor review, thesis document, and defense slides.<br/>* `STATIQ-20` (6 h): Add backend/frontend `Dockerfile`s to `docker-compose.yml`, clean-env startup audit, and SAST/secret scan. | All NFR/FR thresholds demonstrated or gaps transparently explained; clean `docker compose up` reproducibility verified; tag `final-defense` ready. |

---

## 6. Quantitative & Financial Risk Register (All 7 Mandatory PA2 Fields)

### 6.1. Valuation Assumptions & EMV Formula
To quantify schedule, technical, and **financial** exposure transparently for Design Review:
* **Opportunity-cost engineering rate:** **`$15.00 / hour`** (**`7,500 KZT / hour`** at reference rate `1 USD = 500 KZT`).
* **Direct expenditure categories:** Paid LLM API tokens (`gemini-3.5-flash-lite` primary + `claude-3-5-sonnet-latest` fallback) and optional temporary cloud VM compute for isolated 4-vCPU / 8 GB RAM load tests.
* **Qualitative Scales:** Probability `P` (`1` = ≤15%, `2` = 16–30%, `3` = 31–45%, `4` = 46–65%, `5` = >65%); Impact `I` (`1` = Minimal, `2` = Minor, `3` = Moderate, `4` = Major, `5` = Critical).
* **Expected Monetary Value (EMV):** $\text{EMV} = P_{\text{decimal}} \times \text{Cost Estimate}$ (reported in USD and KZT).

### 6.2. Risk Register (`RSK-01` .. `RSK-08`)

| ID | Description (with Category) | Probability (`P%`, `1–5`) | Impact (`1–5`) | Cost Estimate (Hours / Direct + Total USD / KZT) & **EMV** | Owner | Response (Mitigation & Contingency) |
|---|---|---:|---:|---|---|---|
| **RSK-01** | **EXT — LLM API Rate Limiting & Service Outages:** Primary `gemini-3.5-flash-lite` API returns HTTP 429/503 or times out during live demos or benchmarks. | 40% (`3/5`) | `5/5` (Critical) | 6 h rework (`$90`) + `$10` backup API = **`$100` (`50,000 KZT`)**<br/>**EMV:** `$40.00` (`20,000 KZT`) | Aldiyar Khassenov *(consult: Islam Omirzak)* | **Mitigation:** `LlmClientOrchestrator` retry + exponential backoff + Anthropic Claude fallback (`FR-08`).<br/>**Contingency:** Run recorded deterministic mock fixture for offline demo backup. |
| **RSK-02** | **TECH — Project Loom Carrier-Thread Pinning:** Native ONNX JNI inference blocks Virtual Thread carriers, inflating `p95` latency above 95 ms. | 30% (`3/5`) | `4/5` (Major) | 12 h rework = **`$180` (`90,000 KZT`)**<br/>**EMV:** `$54.00` (`27,000 KZT`) | Aldiyar Khassenov | **Mitigation:** Dedicated `FixedThreadPool` sized to CPU cores (`ADR-02`); JFR `jdk.VirtualThreadPinned` audit (`STATIQ-18`).<br/>**Contingency:** Offload ONNX runtime to a local Unix-socket sidecar container. |
| **RSK-03** | **TECH — OpenAPI Schema Fragmentation & Heap Bloat:** Expanding corpus to 85 ops with deep `$ref` graphs triggers excessive heap allocation (`>1500 MB`). | 20% (`2/5`) | `4/5` (Major) | 8 h rework = **`$120` (`60,000 KZT`)**<br/>**EMV:** `$24.00` (`12,000 KZT`) | Aldiyar Khassenov | **Mitigation:** Two-pass streaming Jackson parser, `visited_refs` cycle guard, max depth `10` (`FR-01`).<br/>**Contingency:** Degrade to endpoint-summary metadata indexing for ultra-deep optional branches. |
| **RSK-04** | **SCHED — Scope Creep & Overextension:** Attempting post-MVP extensions (SSE streaming, `POST /api/ingest`, OCR) risks missing Week 10 defense deadline. | 35% (`3/5`) | `3/5` (Moderate) | 10 h schedule slip = **`$150` (`75,000 KZT`)**<br/>**EMV:** `$52.50` (`26,250 KZT`) | Aldiyar Khassenov *(consult: Islam Omirzak)* | **Mitigation:** Strict MoSCoW gate (`docs/requirements.md` §1.2, §5); SSE & `POST /api/ingest` locked Out-of-Scope.<br/>**Contingency:** Defer non-critical UI animations; prioritize benchmark & Docker reproducibility. |
| **RSK-05** | **OPS — Benchmark Environment Variance & Flakiness:** Background OS tasks skew Gatling latency (`p95`) or PostgreSQL cache warmth during Week 9 runs. | 25% (`2/5`) | `4/5` (Major) | 6 h re-runs = **`$90` (`45,000 KZT`)**<br/>**EMV:** `$22.50` (`11,250 KZT`) | Aldiyar Khassenov | **Mitigation:** Locked 50 warm-up + 500 measured runs on fixed 4-vCPU / 8 GB RAM profile (`verification_plan.md` §4).<br/>**Contingency:** Repeat runs in quiet window; report median, p95, p99, and 95% bootstrap CI. |
| **RSK-06** | **SCHED — Supervisor Feedback / Standards Misalignment:** Late objections to ISO 29148/42010 standards alignment or architecture design require doc/code rework. | 20% (`2/5`) | `4/5` (Major) | 8 h revision = **`$120` (`60,000 KZT`)**<br/>**EMV:** `$24.00` (`12,000 KZT`) | Aldiyar Khassenov *(consult: Islam Omirzak)* | **Mitigation:** Early PA2 Standards Check (`docs/standards_check.md`) & bi-weekly review log (`docs/supervisor_feedback.md`).<br/>**Contingency:** Promote supervisor requests to P0 blocker tickets on YouTrack immediately. |
| **RSK-07** | **FIN — LLM API Quota & Token Budget Overrun:** Repeated runs of 250-query + 50-OOD + Naive Dense RAG baseline + retries exceed free/planned Gemini & Claude budgets. | 45% (`3/5`) | `3/5` (Moderate) | `$60` direct API spend + 2 h tuning (`$30`) = **`$90` (`45,000 KZT`)**<br/>**EMV:** `$40.50` (`20,250 KZT`) | Aldiyar Khassenov | **Mitigation:** Use cost-efficient `gemini-3.5-flash-lite` (`thinking_level=MINIMAL`), hard max-output token cap (`2048`), dry-run smoke test on 10 queries before full 250-query sweep, and monthly provider billing alerts.<br/>**Contingency:** Cache raw LLM responses locally per benchmark run ID to prevent paid re-evaluations; limit Anthropic fallback calls to genuine primary failures. |
| **RSK-08** | **FIN — Unplanned Cloud / Compute Provisioning Costs:** Local workstation cannot isolate 4 vCPU / 8 GB RAM for concurrent PostgreSQL + Gatling load benchmarks, requiring rented cloud VM hours. | 30% (`2/5`) | `3/5` (Moderate) | `$40` cloud VM rental + 4 h setup (`$60`) = **`$100` (`50,000 KZT`)**<br/>**EMV:** `$30.00` (`15,000 KZT`) | Aldiyar Khassenov | **Mitigation:** Use Docker CPU/memory limits locally (`--cpus=4 --memory=8g`) and stop idle containers promptly.<br/>**Contingency:** Provision an ephemeral spot/on-demand Linux VM only for the 2–4 hour Week 9 benchmark window with auto-shutdown billing cap (`<= $40`). |

* **Aggregate Portfolio Risk Exposure (Total EMV):** **`$287.50` (`143,750 KZT`)** — exact split: **`$43.00` (`21,500 KZT`)** direct API/cloud spend risk (`RSK-01` backup API `$4.00` + `RSK-07` API `$27.00` + `RSK-08` VM `$12.00`) + **`$244.50` (`122,250 KZT`)** engineering rework/schedule risk (sum of all 8 rows: `40.00 + 54.00 + 24.00 + 52.50 + 22.50 + 24.00 + 40.50 + 30.00 = $287.50`).

---

## 7. Immediate Next Steps (Transition from PA2 to Sprint 2)

1. Complete final PA2 Word report audit and verify all repository deliverables on `capstone/pa2`.
2. Export PA2 Word report, run final consistency & secret audit, and apply immutable Git tag **`pa2`** on `capstone/pa2`.
3. Begin **Sprint 2 (Weeks 5–6)**: execute `STATIQ-13` (corpus expansion to 85 ops / >140 pp) and `STATIQ-14` (`gemini-3.5-flash-lite` `thinking_level=MINIMAL` request alignment and RRF tuning).

