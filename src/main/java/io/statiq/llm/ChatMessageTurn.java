package io.statiq.llm;

/**
 * Normalized conversation history turn passed to external LLM providers.
 */
public record ChatMessageTurn(String role, String content) {
}
