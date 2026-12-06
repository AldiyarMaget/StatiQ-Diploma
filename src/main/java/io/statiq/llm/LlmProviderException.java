package io.statiq.llm;

/**
 * Exception raised when an external LLM provider invocation fails, carrying retryability
 * and optional HTTP status code metadata for orchestrator backoff and failover decisions.
 */
public class LlmProviderException extends RuntimeException {

    private final boolean retryable;
    private final Integer statusCode;

    public LlmProviderException(String message, boolean retryable, Integer statusCode) {
        super(message);
        this.retryable = retryable;
        this.statusCode = statusCode;
    }

    public LlmProviderException(String message, boolean retryable, Integer statusCode, Throwable cause) {
        super(message, cause);
        this.retryable = retryable;
        this.statusCode = statusCode;
    }

    public boolean isRetryable() {
        return retryable;
    }

    public Integer getStatusCode() {
        return statusCode;
    }
}
