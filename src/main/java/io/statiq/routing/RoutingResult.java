package io.statiq.routing;

import java.util.Objects;

/**
 * Result of in-memory semantic intent classification containing the single-pass query embedding
 * reused by downstream hybrid retrieval to prevent double-embedding (FR-03, NFR-01).
 */
public record RoutingResult(
        UserIntent intent,
        float[] queryEmbedding,
        double confidence,
        long routingLatencyMs
) {

    public RoutingResult {
        Objects.requireNonNull(intent, "intent must not be null");
        Objects.requireNonNull(queryEmbedding, "queryEmbedding must not be null");
    }
}
