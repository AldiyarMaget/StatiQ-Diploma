package io.statiq.llm;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.net.SocketTimeoutException;
import java.net.http.HttpTimeoutException;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.TimeoutException;

/**
 * Orchestrates LLM inference across a primary provider (Google Gemini) with exponential backoff
 * retries on transient HTTP 429/503/timeout failures and automated failover to {@link FallbackLlmClient} (FR-08).
 */
@Service
public class LlmClientOrchestrator {

    private static final Logger log = LoggerFactory.getLogger(LlmClientOrchestrator.class);

    private final PrimaryLlmClient primaryClient;
    private final FallbackLlmClient fallbackClient;
    private final LlmProperties properties;

    public LlmClientOrchestrator(
            PrimaryLlmClient primaryClient,
            FallbackLlmClient fallbackClient,
            LlmProperties properties
    ) {
        this.primaryClient = Objects.requireNonNull(primaryClient, "primaryClient must not be null");
        this.fallbackClient = Objects.requireNonNull(fallbackClient, "fallbackClient must not be null");
        this.properties = Objects.requireNonNull(properties, "properties must not be null");
    }

    public String generate(String systemPrompt, String userPrompt, List<ChatMessageTurn> history) {
        LlmProperties.Retry retryConfig = properties.getRetry();
        int maxAttempts = Math.max(1, retryConfig.getMaxAttempts());
        long backoffMs = Math.max(0L, retryConfig.getInitialBackoffMs());
        double multiplier = Math.max(1.0, retryConfig.getMultiplier());

        Exception primaryFailure = null;

        if (primaryClient.isAvailable()) {
            for (int attempt = 1; attempt <= maxAttempts; attempt++) {
                try {
                    return primaryClient.generate(systemPrompt, userPrompt, history);
                } catch (Exception ex) {
                    primaryFailure = ex;
                    boolean retryable = isRetryableFailure(ex);
                    if (retryable && attempt < maxAttempts) {
                        log.warn("Primary LLM attempt {}/{} failed transiently ({}). Backing off {}ms before retry.",
                                attempt, maxAttempts, ex.getMessage(), backoffMs);
                        sleepBackoff(backoffMs);
                        backoffMs = Math.round(backoffMs * multiplier);
                    } else {
                        log.warn("Primary LLM failed on attempt {}/{} (retryable={}): {}",
                                attempt, maxAttempts, retryable, ex.getMessage());
                        break;
                    }
                }
            }
        } else {
            log.info("Primary LLM client is unconfigured/unavailable; routing directly to fallback provider.");
        }

        if (fallbackClient.isAvailable()) {
            log.info("Activating FallbackLlmClient after primary provider failure.");
            try {
                return fallbackClient.generate(systemPrompt, userPrompt, history);
            } catch (LlmProviderException ex) {
                throw ex;
            } catch (Exception ex) {
                throw new LlmProviderException(
                        "Fallback LLM provider failed: " + ex.getMessage(),
                        false,
                        503,
                        ex
                );
            }
        }

        if (primaryFailure instanceof LlmProviderException lpe) {
            throw lpe;
        }
        throw new LlmProviderException(
                "No LLM provider available to fulfill generation request"
                        + (primaryFailure != null ? ": " + primaryFailure.getMessage() : ""),
                false,
                503,
                primaryFailure
        );
    }

    static boolean isRetryableFailure(Throwable throwable) {
        if (throwable instanceof LlmProviderException lpe) {
            if (lpe.isRetryable()) {
                return true;
            }
            if (Integer.valueOf(429).equals(lpe.getStatusCode()) || Integer.valueOf(503).equals(lpe.getStatusCode())) {
                return true;
            }
        }

        Throwable cursor = throwable;
        while (cursor != null) {
            if (cursor instanceof TimeoutException
                    || cursor instanceof SocketTimeoutException
                    || cursor instanceof HttpTimeoutException) {
                return true;
            }
            String message = cursor.getMessage() != null ? cursor.getMessage().toLowerCase(Locale.ROOT) : "";
            if (message.contains("429")
                    || message.contains("503")
                    || message.contains("timeout")
                    || message.contains("timed out")
                    || message.contains("too many requests")
                    || message.contains("rate limit")
                    || message.contains("quota")
                    || message.contains("service unavailable")
                    || message.contains("overloaded")) {
                return true;
            }
            cursor = cursor.getCause();
        }
        return false;
    }

    private static void sleepBackoff(long backoffMs) {
        if (backoffMs <= 0L) {
            return;
        }
        try {
            Thread.sleep(backoffMs);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new LlmProviderException("Interrupted during LLM exponential backoff", false, 503, ex);
        }
    }
}
