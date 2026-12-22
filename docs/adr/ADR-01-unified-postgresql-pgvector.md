# ADR-01: Unified PostgreSQL 16 + pgvector Storage Model

| Field | Value |
|---|---|
| **ID** | `ADR-01` |
| **Status** | Accepted (Implemented in PoC) |
| **Date** | 2026-12-21 (Week 4, PA2 Baseline) |
| **Decision Owner** | Aldiyar Khassenov |
| **Linked Requirements** | `FR-04` (Hybrid RRF Retrieval), `NFR-01` (Latency SLA ≤ 95 ms), `NFR-02` (ACID Co-location), `NFR-03` (CPU/Memory Footprint) |
| **Quality Attributes** | Data Consistency (ACID), Operational Simplicity, Query Latency, Maintainability |

---

## Context

StatIQ must store and query three tightly coupled data representations for every ingested document chunk:
1. Structured relational and JSONB metadata (`source_file`, `doc_type`, `section_path`, HTTP method, route path, OpenAPI tags).
2. Lexical full-text inverted index (`tsvector`) for exact alphanumeric codes, HTTP status codes (e.g., `104`, `422`), and parameter names.
3. Dense 384-dimensional semantic vectors (`e5-small-v2-q`) indexed via HNSW for natural-language recall.

Splitting these across two separate engines (a relational DB plus a standalone vector DB) introduces distributed dual-write failure modes, synchronization drift during crashes or re-indexing, and extra container overhead on CPU-only environments.

## Decision

Use **a single PostgreSQL 16 database with the `pgvector` extension** (`pgvector/pgvector:pg16`), co-locating relational columns, a generated `STORED` `tsvector` column with a **GIN index**, and a `vector(384)` column with an **HNSW cosine index** (`vector_cosine_ops`) inside the single table `statiq_embeddings` (managed via Flyway migration `V1__init_statiq_schema.sql`).

## Alternatives Considered

| Alternative | Pros | Cons / Reason Rejected |
|---|---|---|
| **Dedicated Vector DB (`Qdrant` / `Milvus`) + PostgreSQL** | Purpose-built vector filtering, horizontal sharding at billion-vector scale, built-in memory tuning. | Introduces **dual-write consistency risk** between metadata and embeddings (violates `NFR-02`), doubles infrastructure complexity in Docker Compose, and adds cross-service network hops within the 95 ms SLA. Overkill for corporate documentation corpora (<100k–1M chunks). |
| **Embedded Columnar Vector Store (`LanceDB` / `Chroma`)** | Minimal deployment footprint; runs directly against local files/directories. | Weak transactional ACID guarantees under concurrent writes/reads, limited SQL join/CTE ergonomics for parallel `tsvector` + HNSW RRF fusion, and less mature Spring Boot / Flyway ecosystem integration. |
| **Separate Elasticsearch/OpenSearch + Vector DB** | Best-in-class BM25 lexical scoring and distributed full-text analytics. | High JVM memory overhead (violates `NFR-03` 8 GB reference box budget) and three-way synchronization complexity for a single-developer capstone. |

## Trade-offs & Consequences

* **Positive:**
  * Atomic ACID transactions guarantee **0% metadata-to-vector drift** across restarts or failed ingestion runs (`NFR-02`).
  * Single SQL CTE query executes lexical (`GIN`) and dense (`HNSW`) retrieval in parallel and applies RRF/filtering inside one database connection.
  * Flyway manages schema evolution reproducibly alongside Spring Boot and Testcontainers (`pgvector/pgvector:pg16`).
* **Negative / Accepted Risks:**
  * PostgreSQL HNSW tuning (`shared_buffers`, `work_mem`, autovacuum) requires attention as corpus size grows (mitigated in `RSK-05` and standardized benchmark environment).
  * Not designed for web-scale billion-vector sharding without adding extensions such as Citus (explicitly Out-of-Scope in SRS §1.2).
