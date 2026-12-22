# ADR-02: In-Process ONNX Runtime with Dedicated FixedThreadPool Isolation

| Field | Value |
|---|---|
| **ID** | `ADR-02` |
| **Status** | Accepted (Implemented in PoC) |
| **Date** | 2026-12-21 (Week 4, PA2 Baseline) |
| **Decision Owner** | Aldiyar Khassenov |
| **Linked Requirements** | `FR-02` (Markdown Chunking), `FR-03` (Local Intent Routing), `NFR-01` (Latency ≤ 95 ms), `NFR-03` (CPU-Only Footprint), `NFR-04` (Zero Virtual Thread Pinning), `NFR-05` (Data Privacy / Local Vectorization) |
| **Quality Attributes** | Concurrency Safety, Low Latency, Privacy/Security, Operational Simplicity |

---

## Context

StatIQ runs on **Java 21 with Project Loom Virtual Threads** (`spring.threads.virtual.enabled=true`) to handle concurrent HTTP queries efficiently. Query and passage embeddings are computed using the quantized multilingual/English **E5-Small-v2 (`e5-small-v2-q`, 384D)** model via ONNX Runtime JNI bindings (`langchain4j-embeddings-e5-small-v2-q`).

Invoking blocking native JNI code directly on a Virtual Thread risks **carrier thread pinning**, stalling unrelated HTTP requests and degrading p95 latency under concurrent load (`C=10`). Conversely, offloading embeddings to an external Python/FastAPI service adds serialization overhead, extra network latency, and operational complexity.

## Decision

Execute ONNX embedding inference **in-process inside the JVM**, strictly isolated behind a **dedicated platform `FixedThreadPool`** sized to available CPU cores (`Runtime.getRuntime().availableProcessors()`, configurable via `statiq.embedding.pool-size`) in `OnnxEmbeddingService`. Virtual threads submit tasks asynchronously and park cleanly without pinning carrier threads.

All queries and passages strictly prepend E5 asymmetric prefixes (`query: ` and `passage: `), and the `LocalIntentRouter` computes the query embedding once per request and passes it to `RetrievalService` (preventing double-embedding).

## Alternatives Considered

| Alternative | Pros | Cons / Reason Rejected |
|---|---|---|
| **External Python Embedding Microservice (FastAPI + SentenceTransformers)** | Rich Python ML ecosystem; independent process scaling and GPU offloading if available. | Adds ~10–30 ms HTTP/JSON loopback overhead per query, doubles container memory footprint, introduces inter-process failure modes, and complicates CI/Testcontainers reproducibility. |
| **Direct ONNX JNI Calls on Virtual Threads (No Isolation)** | Slightly less boilerplate code; no custom executor lifecycle management. | High risk of **JDK 21 carrier thread pinning** during native JNI execution (`NFR-04` violation), causing tail-latency spikes (`p95 > 95 ms`) under concurrent queries. |
| **Hosted Cloud Embedding API (e.g., OpenAI/Vertex Embeddings)** | Zero local CPU/RAM inference load on the backend container. | Breaks local privacy/security boundary (sends raw corpus chunks externally before routing, impacting `NFR-05`), adds recurring per-token costs, and blows past the `<= 25 ms` embedding latency budget (`NFR-01`). |

## Trade-offs & Consequences

* **Positive:**
  * Zero external network calls for vectorization; raw internal documentation never leaves the host during indexing (`NFR-05`).
  * Bounded CPU thread contention and verifiable platform-thread execution (unit-tested in `OnnxEmbeddingServiceTest`, ready for JFR `jdk.VirtualThreadPinned` profiling in Week 9).
  * Single JVM deployment artifact simplifies reproducible Docker and Testcontainers execution.
* **Negative / Accepted Risks:**
  * Quantized `e5-small-v2-q` trades modest absolute semantic ceiling compared to larger 768D/1024D models in exchange for CPU-only speed and 384D memory efficiency.
  * Native ONNX libraries require explicit lifecycle cleanup (`@PreDestroy` executor shutdown) and consume native off-heap memory (monitored under `NFR-03` and `RSK-02`).
