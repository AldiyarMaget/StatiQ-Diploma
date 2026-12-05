package io.statiq.api;

/**
 * Response payload for {@code GET /api/status}.
 */
public record SystemStatusResponse(
        String status,
        String database,
        boolean pgvectorEnabled,
        String embeddingModel,
        int embeddingDimension,
        long documentsLoaded,
        long segmentsIndexed
) {
}
