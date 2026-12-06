package io.statiq.llm;

import java.util.List;

/**
 * Secondary fallback LLM provider contract invoked after primary provider exhaustion (FR-08).
 */
public interface FallbackLlmClient {

    String generate(String systemPrompt, String userPrompt, List<ChatMessageTurn> history);

    default boolean isAvailable() {
        return true;
    }
}
