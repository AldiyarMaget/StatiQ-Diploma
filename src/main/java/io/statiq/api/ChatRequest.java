package io.statiq.api;

import io.statiq.llm.ChatMessageTurn;
import io.statiq.llm.PromptBuilder;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Synchronous chat request payload supporting both {@code messages} and {@code history} keys
 * and dual-persona {@code mode} selection ({@code user} vs. {@code analyst}).
 */
public record ChatRequest(
        String question,
        String mode,
        List<ChatHistoryMessage> messages,
        List<ChatHistoryMessage> history
) {

    private static final int MAX_HISTORY_TURNS = 10;

    public String normalizedMode() {
        return PromptBuilder.MODE_ANALYST.equalsIgnoreCase(mode != null ? mode.trim() : "")
                ? PromptBuilder.MODE_ANALYST
                : PromptBuilder.MODE_USER;
    }

    /**
     * Resolves conversational history from {@code messages} (preferred if non-empty) or {@code history},
     * filters to valid {@code user}/{@code assistant} turns, and retains at most the last 10 turns.
     */
    public List<ChatMessageTurn> resolvedHistory() {
        List<ChatHistoryMessage> raw = (messages != null && !messages.isEmpty())
                ? messages
                : (history != null ? history : List.of());

        if (raw.isEmpty()) {
            return List.of();
        }

        List<ChatMessageTurn> valid = new ArrayList<>(raw.size());
        for (ChatHistoryMessage item : raw) {
            if (item == null || item.role() == null || item.content() == null || item.content().isBlank()) {
                continue;
            }
            String role = item.role().trim().toLowerCase(Locale.ROOT);
            if ("user".equals(role) || "assistant".equals(role)) {
                valid.add(new ChatMessageTurn(role, item.content().trim()));
            }
        }

        if (valid.size() <= MAX_HISTORY_TURNS) {
            return List.copyOf(valid);
        }
        return List.copyOf(valid.subList(valid.size() - MAX_HISTORY_TURNS, valid.size()));
    }
}
