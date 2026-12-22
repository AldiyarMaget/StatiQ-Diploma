# Standards Applicability Check & Architectural Mapping: StatIQ Platform

| Metadata | Value |
|---|---|
| **Document ID** | `STATIQ-STD-PA2` |
| **Milestone** | PA2 — Project Plan, Requirements and Design (Week 4) |
| **Submission Deadline** | 27 December 2026, 23:59 |
| **Author** | Aldiyar Khassenov (Individual Project, 6B06102 Software Engineering) |
| **Academic Supervisor** | Islam Omirzak |

---

## 1. Purpose & Selective Applicability Principle

In accordance with PA2 guidelines (*"Standards are applied where relevant, not copied"*), this document performs a documented **applicability check** rather than reproducing standard text verbatim. It maps StatIQ's requirements specification (`docs/requirements.md`), architectural representations (`docs/architecture.md`, `diagrams/`), and design decisions (`docs/adr/`) against:

1. **ISO/IEC/IEEE 29148:2018** — Systems and software engineering: Life cycle processes — Requirements engineering [1].
2. **ISO/IEC/IEEE 42010:2022** — Software, systems and enterprise: Architecture description [2].

---

## 2. ISO/IEC/IEEE 29148:2018 Applicability Check (Requirements Engineering)

### 2.1. Applicability Decision
**Status: Partially Applicable (Applied Selectively).**  
Full formal defense/aerospace compliance artifacts (e.g., Concept of Operations, acquisition-contract StRS) are disproportionate for a 10-week, 150-hour individual capstone project. However, ISO/IEC/IEEE 29148:2018 clauses governing **SRS structure**, **individual requirement quality characteristics**, **prioritization**, **verifiability**, and **bidirectional traceability** directly reduce ambiguity and ensure every mandatory requirement can be tested.

### 2.2. Clause-to-Artifact Mapping

| ISO/IEC/IEEE 29148:2018 Aspect | Applicability | How StatIQ Applies It (`docs/requirements.md`) | Evidence / Verification |
|---|---|---|---|
| **SRS Scope & Boundaries (Sec. 9.6 / Cl. 9.6.2)** | **Applicable** | Section 1.2 explicitly separates **In-Scope (MVP)** (`ApplicationRunner` startup ingestion, synchronous JSON `POST /api/chat`) from **Out-of-Scope / Target Extensions** (SSE streaming, `POST /api/ingest`, OCR, write-back API mutations, multi-region clustering). | `docs/requirements.md` §1.2 |
| **User Classes & Operating Personas** | **Applicable** | Section 2 defines two distinct personas (`User` vs. `Analyst`) with concrete interaction expectations driving FR-06. | `docs/requirements.md` §2 |
| **Unique Identification & Singular Statements** | **Applicable** | Every requirement carries a unique immutable identifier (`FR-01`..`FR-10`, `NFR-01`..`NFR-06`) expressing one cohesive capability or quality constraint. | `docs/requirements.md` §3–§4 |
| **Requirement Quality Characteristics** (*Necessary, Unambiguous, Complete, Consistent, Feasible, Verifiable, Traceable*) | **Applicable** | Quantitative thresholds eliminate vague terms ("fast", "accurate"): e.g., `<= 450` WordPiece tokens (FR-02), `>= 90%` routing accuracy on `N=200` (FR-03), `MRR >= 0.85` (FR-04), `>= 95%` `[INSUFFICIENT_CONTEXT]` on 50 OOD prompts (FR-05), `p95 <= 95 ms` pre-generation latency at `C=10` (NFR-01), zero `jdk.VirtualThreadPinned` events (NFR-04). | `docs/requirements.md` §3–§4, `docs/verification_plan.md` |
| **Prioritization** | **Applicable** | MoSCoW taxonomy (`Must Have`, `Should Have`, `Could Have`, `Won't Have`) applied across all FR/NFR and reflected in the **Prioritized Product Backlog** (`BL-01`..`BL-16`). | `docs/requirements.md` §1.3, §5 |
| **Verification Methods & Acceptance Criteria** | **Applicable** | Each FR/NFR defines a concrete test method (unit test, integration test, Gatling load profile, JFR profiling, SAST/secret scan) and deterministic Pass/Fail condition. | `docs/requirements.md` §3–§4, §7 |
| **Bidirectional Traceability (RTM)** | **Applicable** | Requirements trace upward to Proposal Objectives & Stakeholder Interviews (`docs/interviews.md`) and downward to exact test classes/methods and planned Weeks 7–9 benchmarks. | `docs/requirements.md` §6–§7 |
| **Formal Acquisition / Contract Sign-off & SyRS** | **Not Applicable** | Excluded: individual academic capstone with no external procurement contract or multi-vendor subsystem specification. | Documented exclusion |

---

## 3. ISO/IEC/IEEE 42010:2022 Applicability Check (Architecture Description)

### 3.1. Applicability Decision
**Status: Partially Applicable (Applied Selectively).**  
ISO/IEC/IEEE 42010:2022 provides a clean conceptual framework linking **stakeholders → concerns → viewpoints → views → architecture decisions/rationale**. Applying this mapping prevents disconnected diagrams and guarantees that every architectural diagram in `diagrams/` answers a concrete engineering concern.

### 3.2. Stakeholders & Architectural Concerns

| Stakeholder | Primary Architectural Concerns |
|---|---|
| **Technical Integration Analyst (`Analyst`)** | Exact OpenAPI route signatures, nested `$ref` preservation (depth ≤ 10), zero parameter drift, reproducible schemas. |
| **General Operational User (`User`)** | Clear procedural answers without raw JSON noise, visual workflow diagrams (Mermaid SVG), transparent source citations and OOD refusals. |
| **Data Governance & Regulation Owner** | Grounded responses with 100% source attribution, read-only guarantee (no mutating API writes), zero PII/secret leakage, ACID consistency. |
| **Solo Software Engineer (Author)** | CPU-only feasibility, bounded memory (`<= 1500 MB` ingestion heap), single-database simplicity, maintainable modular monolith, deterministic testing. |
| **Academic Supervisor & Examination Committee** | Standards traceability, risk mitigation via PoC, justified alternatives/trade-offs, empirical baseline comparison, reproducible execution. |

### 3.3. Viewpoints-to-Views Mapping

| ISO/IEC/IEEE 42010 Viewpoint | StatIQ Architectural View | Editable Source & Export | Primary Concerns Addressed |
|---|---|---|---|
| **Context Viewpoint** | System Context (Level 1) | `diagrams/sources/system_context.mmd` / `diagrams/system_context.png` | System boundary, external actors, startup corpus (`./documents`), external LLM APIs over TLS 1.3. |
| **Functional / Scenario Viewpoint** | Use Case Model | `diagrams/sources/use_case.mmd` / `diagrams/use_case.png` | Persona capabilities (`User`, `Analyst`, `ApplicationRunner`), citation & diagram `<<includes>>`/`<<extends>>`. |
| **Logical / Component Viewpoint** | Component Diagram (Draft / Core PoC) | `diagrams/sources/component_diagram.mmd` / `diagrams/component_diagram.png` | Modular decomposition, Virtual Thread isolation (`FixedThreadPool`), dependency direction, single-pass embedding flow. |
| **Information / Data Viewpoint** | ER / Database Schema | `diagrams/sources/er_schema.mmd` / `diagrams/er_schema.png` | Unified relational + `tsvector` + `vector(384)` schema, ACID co-location (NFR-02), HNSW & GIN indexing. |
| **Dynamic / Behavioral Viewpoint** | Execution Flow & Sequence Diagram (`POST /api/chat`) | `diagrams/sources/execution_flow.mmd`, `diagrams/sources/sequence_chat.mmd` (+ `.png`) | Request lifecycle, parallel retrieval + RRF fusion, `[INSUFFICIENT_CONTEXT]` branch, Gemini→Anthropic failover, synchronous JSON delivery. |
| **Deployment / Physical Viewpoint** | Deployment Diagram | `diagrams/sources/deployment_diagram.mmd` / `diagrams/deployment_diagram.png` | Host JVM + in-process ONNX runtime, Docker Compose `pgvector/pgvector:pg16`, UI prototype port `:5173`, TLS 1.3 egress, Week 10 containerization roadmap. |
| **Architecture Rationale & Decisions** | Architecture Decision Records (ADRs) | `docs/adr/ADR-01..04-*.md` | Justified trade-offs and rejected alternatives linked to FR/NFR and quality attributes. |

*(Formal Architecture Description Languages such as ArchiMate/SysML and cross-organization enterprise repository frameworks are marked **Not Applicable** for a single-service individual capstone.)*

---

## 4. References (IEEE Style)

[1] *ISO/IEC/IEEE International Standard — Systems and software engineering — Life cycle processes — Requirements engineering*, ISO/IEC/IEEE 29148:2018(E), Nov. 2018.

[2] *ISO/IEC/IEEE International Standard — Software, systems and enterprise — Architecture description*, ISO/IEC/IEEE 42010:2022(E), Nov. 2022.
