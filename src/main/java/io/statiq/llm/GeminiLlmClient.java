package io.statiq.llm;

import dev.langchain4j.data.message.AiMessage;
import dev.langchain4j.data.message.ChatMessage;
import dev.langchain4j.data.message.SystemMessage;
import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.ChatLanguageModel;
import dev.langchain4j.model.googleai.GoogleAiGeminiChatModel;
import dev.langchain4j.model.output.Response;
import jakarta.annotation.PostConstruct;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

/**
 * Primary Google Gemini client powered by {@code langchain4j-google-ai-gemini}.
 */
@Component
public class GeminiLlmClient implements PrimaryLlmClient {

    private static final Logger log = LoggerFactory.getLogger(GeminiLlmClient.class);
    private static final String PLACEHOLDER_KEY = "your-gemini-api-key-here";

    private final LlmProperties.Gemini geminiProperties;
    private volatile ChatLanguageModel chatModel;

    public GeminiLlmClient(LlmProperties properties) {
        this.geminiProperties = Objects.requireNonNull(properties, "properties must not be null").getGemini();
    }

    @PostConstruct
    void logConfigurationStatus() {
        String sanitized = sanitizeKey(geminiProperties.getApiKey());
        log.info("Gemini client configured: model={}, keyPresent={}, keyLength={}",
                geminiProperties.getModel(), isAvailable(), sanitized.length());
    }

    @Override
    public boolean isAvailable() {
        String trimmed = sanitizeKey(geminiProperties.getApiKey());
        return !trimmed.isBlank() && !PLACEHOLDER_KEY.equalsIgnoreCase(trimmed);
    }

    @Override
    public String generate(String systemPrompt, String userPrompt, List<ChatMessageTurn> history) {
        if (!isAvailable()) {
            throw new LlmProviderException("GEMINI_API_KEY is not configured", false, null);
        }

        List<ChatMessage> messages = new ArrayList<>();
        if (systemPrompt != null && !systemPrompt.isBlank()) {
            messages.add(SystemMessage.from(systemPrompt));
        }
        if (history != null) {
            for (ChatMessageTurn turn : history) {
                if (turn == null || turn.content() == null || turn.content().isBlank()) {
                    continue;
                }
                if ("assistant".equalsIgnoreCase(turn.role())) {
                    messages.add(AiMessage.from(turn.content()));
                } else if ("user".equalsIgnoreCase(turn.role())) {
                    messages.add(UserMessage.from(turn.content()));
                }
            }
        }
        messages.add(UserMessage.from(userPrompt));

        try {
            log.debug("Dispatching request to Gemini model {}", geminiProperties.getModel());
            Response<AiMessage> response = getOrCreateModel().generate(messages);
            if (response == null || response.content() == null || response.content().text() == null) {
                throw new LlmProviderException("Empty response received from Gemini API", true, 503);
            }
            return response.content().text();
        } catch (LlmProviderException ex) {
            throw ex;
        } catch (Exception ex) {
            Integer statusCode = extractHttpStatus(ex);
            boolean retryable = isTransientFailure(ex, statusCode);
            throw new LlmProviderException(
                    "Gemini API call failed: " + ex.getMessage(),
                    retryable,
                    statusCode,
                    ex
            );
        }
    }

    private ChatLanguageModel getOrCreateModel() {
        ChatLanguageModel current = this.chatModel;
        if (current == null) {
            synchronized (this) {
                if (this.chatModel == null) {
                    this.chatModel = GoogleAiGeminiChatModel.builder()
                            .apiKey(sanitizeKey(geminiProperties.getApiKey()))
                            .modelName(geminiProperties.getModel())
                            .temperature(geminiProperties.getTemperature())
                            .maxOutputTokens(geminiProperties.getMaxOutputTokens())
                            .timeout(Duration.ofMillis(Math.max(1000L, geminiProperties.getTimeoutMs())))
                            .maxRetries(0)
                            .build();
                }
                current = this.chatModel;
            }
        }
        return current;
    }

    private static Integer extractHttpStatus(Throwable ex) {
        Throwable cursor = ex;
        while (cursor != null) {
            String msg = cursor.getMessage();
            if (msg != null) {
                if (msg.contains("429")) {
                    return 429;
                }
                if (msg.contains("503")) {
                    return 503;
                }
            }
            cursor = cursor.getCause();
        }
        return null;
    }

    private static boolean isTransientFailure(Throwable ex, Integer statusCode) {
        if (Integer.valueOf(429).equals(statusCode) || Integer.valueOf(503).equals(statusCode)) {
            return true;
        }
        Throwable cursor = ex;
        while (cursor != null) {
            String msg = cursor.getMessage() != null ? cursor.getMessage().toLowerCase(Locale.ROOT) : "";
            if (msg.contains("timeout") || msg.contains("timed out")
                    || msg.contains("too many requests") || msg.contains("quota")
                    || msg.contains("service unavailable") || msg.contains("overloaded")) {
                return true;
            }
            cursor = cursor.getCause();
        }
        return false;
    }

    private static String sanitizeKey(String rawKey) {
        if (rawKey == null) {
            return "";
        }
        String trimmed = rawKey.trim();
        if (trimmed.length() >= 2
                && ((trimmed.startsWith("\"") && trimmed.endsWith("\""))
                || (trimmed.startsWith("'") && trimmed.endsWith("'")))) {
            return trimmed.substring(1, trimmed.length() - 1).trim();
        }
        return trimmed;
    }
}
