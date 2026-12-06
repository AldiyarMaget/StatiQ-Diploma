package io.statiq.api;

/**
 * Single conversational turn supplied in {@code messages} or {@code history}.
 */
public record ChatHistoryMessage(String role, String content) {
}
