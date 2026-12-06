package io.statiq.api;

import java.util.List;

/**
 * Synchronous response payload returned by {@code POST /api/chat}.
 */
public record ChatResponse(
        String answer,
        String intent,
        List<String> sources,
        long latencyMs
) {
}
