package io.statiq.api;

/**
 * Response payload for {@code GET /api/health}.
 */
public record HealthResponse(
        String status,
        String service
) {
}
