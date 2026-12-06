package io.statiq.retrieval;

import io.statiq.routing.UserIntent;

import java.util.List;
import java.util.Objects;

/**
 * Aggregated result from hybrid retrieval containing fused chunks and deduplicated provenance sources.
 */
public record RetrievalResult(
        UserIntent intent,
        List<RetrievedChunk> chunks,
        List<String> sources,
        long retrievalLatencyMs
) {

    public RetrievalResult {
        Objects.requireNonNull(intent, "intent must not be null");
        chunks = chunks == null ? List.of() : List.copyOf(chunks);
        sources = sources == null ? List.of() : List.copyOf(sources);
    }
}
