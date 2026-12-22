# StatIQ: Scalable RAG Knowledge Discovery System

> **Design and Implementation of a Scalable RAG Knowledge Discovery System with Hybrid Semantic Routing for Enterprise Documentation and API Services**

[![YouTrack Project](https://img.shields.io/badge/YouTrack-Project%20STATIQ-blue?logo=youtrack)](https://aldiyar.youtrack.cloud/projects/STATIQ)
[![Java](https://img.shields.io/badge/Java-21-orange?logo=openjdk)](https://www.oracle.com/java/)
[![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.2.5-brightgreen?logo=springboot)](https://spring.io/projects/spring-boot)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-blue?logo=postgresql)](https://github.com/pgvector/pgvector)
[![React](https://img.shields.io/badge/Frontend-React%20%2F%20Vite%20%2B%20TS-61DAFB?logo=react)](https://react.dev/)

---

## 📌 Project Overview

**StatIQ** is an enterprise-grade Retrieval-Augmented Generation (RAG) knowledge discovery system designed to unify access across heterogeneous corporate data environments: semi-structured regulatory and methodological guidelines, and machine-readable OpenAPI/Swagger REST contracts.

The solution incorporates hybrid sparse-dense retrieval (Reciprocal Rank Fusion) and lightweight semantic query routing to eliminate contextual noise, parameter drift, and hallucinations in generative language models.

---

## 👥 Project Team & Supervision

* **Lead Software Engineer:** Aldiyar Khassenov (Architecture, Backend Pipeline, Vector Storage, Web Client) — *Individual Project*
* **Academic Supervisor:** Islam Omirzak (Senior Lecturer / PhD Candidate, M.Sc.Ed in Computer Science)
* **Institution:** Astana IT University (AITU), School of Software Engineering
* **Current Stage / Status:** **PA2 — Project Plan, Requirements, Design Review & Proof of Concept** (Week 4; PA2 deadline: 27 December 2026, 23:59). Backend core operates as a verified PoC vertical slice; `client/` is currently an **early clickable UI prototype** (full UI completion scheduled for Weeks 7–8).

---

## 🎯 Problem Statement

In modern distributed enterprise architectures, operational knowledge is divided into two disconnected environments:
1. **Enterprise Metadata Catalogs:** Semi-structured narrative regulations, methodology guidelines, and business indicator dictionaries.
2. **Core Data Platforms & Microservice Registries:** Highly structured, nested OpenAPI/Swagger REST contracts and API schemas.

Standard enterprise search tools and generic LLM interfaces fail due to:
* **Information Fragmentation:** Analysts and developers must manually cross-reference business documentation with technical API contracts located in isolated data silos.
* **Domain Hallucinations & Parameter Drift:** Generic LLMs lack deterministic domain grounding, frequently inventing non-existent API parameters, incorrect HTTP endpoints, and hallucinated payload structures.
* **Persona Misalignment:** Conventional search tools lack role adaptability; business users are overwhelmed by low-level technical JSON payloads, while engineers struggle to extract exact schema contracts from generic descriptive prose.

---

## 🎯 Target Users

* **System & Integration Analysts:** Require deterministic, rapid access to OpenAPI endpoint definitions, JSON request/response schemas, and integration parameters without manual inspection of raw specifications.
* **Methodology Specialists:** Require verified citations of regulatory documentation, business definitions, and operational workflow guidelines.
* **Core Operational Engineers & Support Staff:** Require clear procedural instructions, process state transition workflows, and structured schema visualizers for rapid issue diagnosis.

---

## 🚀 Aim & Objectives

**Aim:** To design, implement, and validate a scalable RAG knowledge discovery system featuring hybrid sparse-dense search, intent-based semantic routing, and a role-adaptive web interface for unified exploration of enterprise documentation and API services.

**Key Objectives:**
1. **Stakeholder Validation:** Conduct structured interviews with 3–5 industry practitioners to formalize domain search pain points and distinguish verified operational requirements from assumptions.
2. **Hierarchical Ingestion Pipeline:** Implement an automated startup ingestion engine (`ApplicationRunner` scanning `./documents`) capable of parsing, chunking, and indexing both Markdown methodology guidelines and structured OpenAPI specifications while preserving schema hierarchies.
3. **Hybrid Search Architecture:** Develop a hybrid retrieval service combining lexical full-text indexing (PostgreSQL tsvector) and dense vector proximity search (pgvector with HNSW indexing) fused via Reciprocal Rank Fusion (RRF), meeting a pre-generation p95 latency SLA of ≤ 95 ms.
4. **Semantic Query Routing:** Design a lightweight routing component to classify user intent and direct queries to relevant data silos, minimizing contextual noise and retrieval latency, with deterministic `[INSUFFICIENT_CONTEXT]` refusal (≥ 95% on 50 OOD prompts).
5. **Role-Adaptive Web Client:** Construct a responsive Web GUI featuring role-differentiated views (User vs. Analyst), synchronous JSON response visualization, source citations, and client-side rendering of Mermaid architectural/workflow diagrams.
6. **Empirical Benchmarking & Evaluation:** Evaluate the system against a standard Dense RAG baseline across retrieval quality metrics (MRR ≥ 0.85, Recall@3 ≥ 90%, Recall@5 ≥ 95%) and execution latency (pre-generation p95 ≤ 95 ms).

---

## 📦 Expected Outcomes & Scope

### In-Scope (MVP Deliverables):
* **Server-Side Core:** High-throughput backend service (Java 21 / Spring Boot 3.2.5) orchestrating startup document parsing (`ApplicationRunner` from `./documents`), vector indexing, and synchronous JSON LLM integration (`POST /api/chat`, `GET /api/status`, `GET /api/health`).
* **Unified Knowledge Store:** Relational database (PostgreSQL 16 with pgvector) ensuring transactional consistency across document chunks, relational metadata, and high-dimensional embeddings.
* **Hierarchical Contract Parser:** Specialized chunker for OpenAPI 3.0 (JSON/YAML) and Markdown documentation.
* **Web Client Application:** Responsive frontend (React / Vite + TypeScript) providing dual-role interaction modes (User vs. Analyst) and client-side Mermaid SVG diagram rendering.
* **Deployment:** Containerized deployment configuration using Docker Compose.

### Out-of-Scope / Target Extensions (Excluded from MVP Stage):
* **Target Extensions (Post-MVP):** Server-Sent Events (SSE) token streaming and on-demand multipart file ingestion (`POST /api/ingest`).
* Processing non-searchable scanned images, audio, or video streams.
* Multi-region distributed database clustering.
* Direct write-back or mutating transaction execution into external enterprise systems.

---

## 🛠 Technology Stack

* **Backend:** Java 21, Spring Boot 3.2.5, LangChain4j
* **Database & Vector Search:** PostgreSQL 16, pgvector (HNSW Indexing)
* **In-Process Embeddings:** ONNX Runtime (`langchain4j-embeddings-e5-small-v2-q`, 384 dimensions)
* **LLM Integration:** Google GenAI SDK (`gemini-3.5-flash-lite`, primary; `thinking_level=MINIMAL` + frozen `system_instruction`), Anthropic Messages API fallback (`claude-3-5-sonnet-latest`, `temperature=0.0`)
* **Frontend:** React, Vite, TypeScript *(early clickable UI prototype at Week 4; full MVP UI Weeks 7–8)*
* **DevOps & Tooling:** Docker Compose, Apache Maven, Git

---

## 🔗 Project Management & Documentation

### Task Tracking & Workflow
* **Issue Tracker (YouTrack):** [StatIQ Project Board](https://aldiyar.youtrack.cloud/projects/STATIQ) *(Tasks: [Issues List](https://aldiyar.youtrack.cloud/issues/STATIQ))*

### Project Documentation (`/docs`)
* **Project Initiation & Scope:**
  * [Project Proposal (Markdown)](docs/proposal.md)
  * [Project Proposal (DOCX)](docs/project_proposal.docx)
* **Project Governance & Planning:**
  * [Project Management, Milestone Roadmap & Risk Governance](docs/project_management.md)
  * [Academic Supervisor Feedback & Continuous Revision Log](docs/supervisor_feedback.md)
* **Domain & Empirical Research:**
  * [Stakeholder Problem Interviews & Empirical Validation](docs/interviews.md)
  * [Literature Review: RAG, Semantic Routing & API Ingestion](docs/literature_review.md)
* **Architectural & Comparative Analysis:**
  * [Architectural Description and Structural Models](docs/architecture.md)
  * [Standards Applicability Check (ISO/IEC/IEEE 29148 & 42010)](docs/standards_check.md)
  * Architecture Decision Records ([`docs/adr/`](docs/adr/)): [ADR-01](docs/adr/ADR-01-unified-postgresql-pgvector.md) | [ADR-02](docs/adr/ADR-02-inprocess-onnx-threadpool-isolation.md) | [ADR-03](docs/adr/ADR-03-hybrid-rrf-local-intent-router.md) | [ADR-04](docs/adr/ADR-04-sync-json-mvp-and-llm-failover.md)
  * [Existing System Comparison & Gap Analysis](docs/system_comparison.md)
  * [Architectural Trade-Off Analysis & Technology Comparison](docs/tech_comparison.md)
* **Specifications, PoC & Verification:**
  * [Software Requirements Specification (SRS), Backlog & RTM](docs/requirements.md)
  * [Proof of Concept (PoC) Report & Reproducible Runbook](docs/poc_report.md)
  * [Verification and Evaluation Plan (Locked Pre-Experiment Protocol)](docs/verification_plan.md)
  * [UX Design, Interactive Scenarios & Prototype Walkthrough](docs/prototype_ux.md)
* **Academic Integrity & AI Compliance:**
  * [AI Usage Log & Key Prompts (PA1 & PA2)](docs/ai-log.md)

### Architectural Diagrams (`/diagrams`)
* **System Context (Level 1):** [PNG](diagrams/system_context.png) | [Source (Mermaid)](diagrams/sources/system_context.mmd)
* **Use Case Model:** [PNG](diagrams/use_case.png) | [Source (Mermaid)](diagrams/sources/use_case.mmd)
* **Component Architecture (Draft / PoC):** [PNG](diagrams/component_diagram.png) | [Source (Mermaid)](diagrams/sources/component_diagram.mmd)
* **ER / Database Schema:** [PNG](diagrams/er_schema.png) | [Source (Mermaid)](diagrams/sources/er_schema.mmd)
* **Execution Flow (`Vin → Vout`):** [PNG](diagrams/execution_flow.png) | [Source (Mermaid)](diagrams/sources/execution_flow.mmd)
* **Sequence Diagram (`POST /api/chat`):** [PNG](diagrams/sequence_chat.png) | [Source (Mermaid)](diagrams/sources/sequence_chat.mmd)
* **Deployment Diagram:** [PNG](diagrams/deployment_diagram.png) | [Source (Mermaid)](diagrams/sources/deployment_diagram.mmd)

---

## 🤖 AI Use Statement

In accordance with Astana IT University academic integrity guidelines, all system architecture, empirical research, stakeholder interviews, scope decisions, and bibliographic verifications in this project were executed and owned by the author (**Aldiyar Khassenov**). Generative AI tools (Gemini and an AI documentation/coding agent) were used strictly in a supportive capacity for cross-document consistency checks, editorial proofreading, table formatting, and IEEE citation alignment. Full disclosure of tool usage and student verification is documented in the [AI Usage Log](docs/ai-log.md).