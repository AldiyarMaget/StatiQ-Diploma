# ADR-04: Synchronous JSON MVP Contract, Gemini 3.5 Flash-Lite Primary Model, and Multi-Provider Failover

| Field | Value |
|---|---|
| **ID** | `ADR-04` |
| **Status** | Accepted (Implemented in PoC; `thinking_level=MINIMAL` hardening in Sprint 2) |
| **Date** | 2026-12-21 (Week 4, PA2 Baseline) |
| **Decision Owner** | Aldiyar Khassenov |
| **Linked Requirements** | `FR-05` (Grounded Refusal `[INSUFFICIENT_CONTEXT]`), `FR-06` (Dual-Role Output), `FR-07` (Mermaid Diagram Validation), `FR-08` (Multi-Provider Failover), `NFR-05` (Security) |
| **Quality Attributes** | Reliability/Availability, Output Integrity, Determinism, Cost Control |

---

## Context

StatIQ must deliver role-adapted answers (`User` vs. `Analyst`) containing mandatory source citations, validated Mermaid.js workflow diagrams, and deterministic `[INSUFFICIENT_CONTEXT]` refusals when evidence is insufficient. Two architectural choices shape the generation layer:
1. **Delivery protocol:** Deliver complete responses as **synchronous JSON** vs. token-by-token **SSE streaming**.
2. **Primary LLM & failover strategy:** Previously drafted around `gemini-2.5-flash` (`temperature=0.0`), which has since been deprecated in favor of `gemini-3.5-flash-lite` (where sampling parameters `temperature`, `top_p`, and `top_k` are deprecated).

## Decision

1. **Synchronous JSON MVP Contract (`POST /api/chat`):** Return a complete atomic JSON DTO (`ChatResponse`: `answer`, `intent`, `sources`, `latencyMs`). This allows `MermaidPostProcessor` and `PromptBuilder.enforcePersonaAndCitations(...)` to run full-document validation, bracket/quote healing, User-mode JSON stripping, and `[INSUFFICIENT_CONTEXT]` normalization *before* the client renders anything. **SSE token streaming is explicitly classified as Out-of-Scope / Target Extension.**
2. **Primary Provider (`gemini-3.5-flash-lite`) + Fallback (`claude-3-5-sonnet-latest`):** Migrate the default primary model in `LlmProperties`, `application.properties`, `.env.example`, and SRS (`FR-08`) to **`gemini-3.5-flash-lite`** (replacing deprecated `gemini-2.5-flash`). Because `temperature`/`top_p`/`top_k` are deprecated on `gemini-3.5-flash-lite`, determinism is enforced via **`thinking_level=MINIMAL`** and a strict, frozen **`system_instruction`**. `temperature=0.0` is retained strictly for the **Anthropic Claude fallback** invoked via exponential backoff retry on HTTP `429`, `503`, or timeout (`6000 ms`).

## Alternatives Considered

| Alternative | Pros | Cons / Reason Rejected |
|---|---|---|
| **Server-Sent Events (SSE) Token Streaming in MVP** | Lower perceived time-to-first-token (TTFT) on long answers. | Prevents atomic full-block validation by `MermaidPostProcessor` (broken partial Mermaid blocks flicker/crash client parsers), complicates deterministic JSON-block stripping in `User` mode, and complicates seamless mid-stream failover on primary HTTP 429/503. Deferred to **Target Extension**. |
| **Single-Provider `gemini-2.5-flash` (No Fallback)** | Simpler configuration with legacy `temperature=0.0` parameter. | `gemini-2.5-flash` is **deprecated**, creating maintenance and shutdown risk. Single-provider design fails completely during live demos or benchmarks upon HTTP 429/503 outages (`RSK-01`). |
| **Self-Hosted Local LLM (Ollama / vLLM 7B–8B)** | Zero external API cost and full air-gapped inference. | Exceeds the 4-vCPU / 8 GB RAM CPU-only reference hardware envelope (`NFR-03`) and yields unacceptable end-to-end latency (>10–30 s per response) without dedicated GPU hardware. |

## Trade-offs & Consequences

* **Positive:**
  * Atomic response delivery guarantees valid Mermaid blocks, verified citations, and clean `[INSUFFICIENT_CONTEXT]` refusal cards with zero partial-stream rendering bugs.
  * Transparent retry + Anthropic fallback protects availability during live committee demonstrations and automated benchmark runs (`FR-08`).
  * `gemini-3.5-flash-lite` reduces per-token inference cost and latency compared to heavier frontier models (mitigating financial risk `RSK-07`).
* **Negative / Accepted Risks:**
  * Higher perceived wait time compared to token streaming until the full JSON payload arrives (mitigated in UI via skeleton shimmer loader; end-to-end SLA `<= 3000 ms`).
  * **Implementation note (Week 4 → Sprint 2):** `GeminiLlmClient` / `LlmProperties` currently sets `model=gemini-3.5-flash-lite` and binds `temperature=0.0`; Sprint 2 (`STATIQ-14`) will explicitly replace deprecated Gemini sampling fields with `thinking_level=MINIMAL` in the SDK request builder while preserving `temperature=0.0` solely for `AnthropicFallbackLlmClient`.
