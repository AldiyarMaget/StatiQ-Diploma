package io.statiq.api;

/**
 * Structured JSON error payload for {@code POST /api/chat} validation and provider failures.
 */
public record ChatErrorResponse(String error, int status) {
}
