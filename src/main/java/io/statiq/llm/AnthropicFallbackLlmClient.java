package io.statiq.llm;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * Fallback LLM client targeting the Anthropic Messages API over HTTPS (FR-08, NFR-05).
 */
@Component
public class AnthropicFallbackLlmClient implements FallbackLlmClient {

    private static final Logger log = LoggerFactory.getLogger(AnthropicFallbackLlmClient.class);
    private static final String ANTHROPIC_VERSION = "2023-06-01";
    private static final String PLACEHOLDER_KEY = "your-anthropic-api-key-here";

    private final LlmProperties.Anthropic anthropicProperties;
    private final RestClient restClient;

    public AnthropicFallbackLlmClient(LlmProperties properties) {
        this.anthropicProperties = Objects.requireNonNull(properties, "properties must not be null").getAnthropic();
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        int timeoutMs = (int) Math.max(1000L, anthropicProperties.getTimeoutMs());
        requestFactory.setConnectTimeout(timeoutMs);
        requestFactory.setReadTimeout(timeoutMs);
        this.restClient = RestClient.builder()
                .requestFactory(requestFactory)
                .build();
    }

    @Override
    public boolean isAvailable() {
        String trimmed = sanitizeKey(anthropicProperties.getApiKey());
        return !trimmed.isBlank() && !PLACEHOLDER_KEY.equalsIgnoreCase(trimmed);
    }

    @Override
    @SuppressWarnings("unchecked")
    public String generate(String systemPrompt, String userPrompt, List<ChatMessageTurn> history) {
        if (!isAvailable()) {
            throw new LlmProviderException("ANTHROPIC_API_KEY is not configured", false, null);
        }

        List<Map<String, Object>> messages = new ArrayList<>();
        if (history != null) {
            for (ChatMessageTurn turn : history) {
                if (turn == null || turn.content() == null || turn.content().isBlank()) {
                    continue;
                }
                if ("user".equalsIgnoreCase(turn.role()) || "assistant".equalsIgnoreCase(turn.role())) {
                    messages.add(Map.of(
                            "role", turn.role().toLowerCase(),
                            "content", turn.content()
                    ));
                }
            }
        }
        messages.add(Map.of("role", "user", "content", userPrompt));

        Map<String, Object> requestBody = new LinkedHashMap<>();
        requestBody.put("model", anthropicProperties.getModel());
        requestBody.put("max_tokens", anthropicProperties.getMaxTokens());
        requestBody.put("temperature", 0.0);
        if (systemPrompt != null && !systemPrompt.isBlank()) {
            requestBody.put("system", systemPrompt);
        }
        requestBody.put("messages", messages);

        try {
            log.debug("Invoking Anthropic fallback model {}", anthropicProperties.getModel());
            Map<String, Object> responseBody = restClient.post()
                    .uri(anthropicProperties.getApiUrl())
                    .header("x-api-key", sanitizeKey(anthropicProperties.getApiKey()))
                    .header("anthropic-version", ANTHROPIC_VERSION)
                    .header(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
                    .body(requestBody)
                    .retrieve()
                    .body(Map.class);

            return extractTextContent(responseBody);
        } catch (RestClientResponseException ex) {
            int code = ex.getStatusCode().value();
            boolean retryable = code == 429 || code == 503;
            throw new LlmProviderException(
                    "Anthropic fallback failed with HTTP " + code + ": " + ex.getResponseBodyAsString(),
                    retryable,
                    code,
                    ex
            );
        } catch (LlmProviderException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new LlmProviderException("Anthropic fallback invocation failed: " + ex.getMessage(), false, 503, ex);
        }
    }

    private static String extractTextContent(Map<String, Object> responseBody) {
        if (responseBody == null) {
            throw new LlmProviderException("Empty response body from Anthropic API", true, 503);
        }
        Object contentObj = responseBody.get("content");
        if (!(contentObj instanceof List<?> contentList) || contentList.isEmpty()) {
            throw new LlmProviderException("Anthropic API response missing content blocks", false, 503);
        }
        for (Object item : contentList) {
            if (item instanceof Map<?, ?> block
                    && "text".equals(block.get("type"))
                    && block.get("text") instanceof String text) {
                return text;
            }
        }
        throw new LlmProviderException("Anthropic API response contained no text block", false, 503);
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
