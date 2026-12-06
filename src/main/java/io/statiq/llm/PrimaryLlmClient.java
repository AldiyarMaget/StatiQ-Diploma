package io.statiq.llm;

import java.util.List;

/**
 * Primary generative LLM provider contract (e.g., Google Gemini Flash).
 */
public interface PrimaryLlmClient {

    String generate(String systemPrompt, String userPrompt, List<ChatMessageTurn> history);

    default boolean isAvailable() {
        return true;
    }
}
