package io.statiq.ingestion;

import ai.djl.huggingface.tokenizers.HuggingFaceTokenizer;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import java.io.InputStream;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Counts BERT WordPiece tokens using the E5-Small-v2 tokenizer bundled on the classpath,
 * falling back to a conservative heuristic only if the tokenizer resource is unavailable.
 */
@Component
public class WordPieceTokenCounter implements AutoCloseable {

    private static final Logger log = LoggerFactory.getLogger(WordPieceTokenCounter.class);
    private static final String DEFAULT_TOKENIZER_RESOURCE = "/e5-small-v2-q-tokenizer.json";
    private static final Pattern FALLBACK_TOKEN_PATTERN = Pattern.compile("[\\p{L}\\p{N}]+|[^\\s\\p{L}\\p{N}]");

    private final HuggingFaceTokenizer tokenizer;
    private final AtomicBoolean closed = new AtomicBoolean(false);

    @Autowired
    public WordPieceTokenCounter() {
        this(DEFAULT_TOKENIZER_RESOURCE);
    }

    WordPieceTokenCounter(String classpathResource) {
        this.tokenizer = loadTokenizer(classpathResource);
    }

    private static HuggingFaceTokenizer loadTokenizer(String classpathResource) {
        if (classpathResource == null || classpathResource.isBlank()) {
            log.warn("Tokenizer resource path is blank; using conservative heuristic fallback.");
            return null;
        }
        try (InputStream stream = WordPieceTokenCounter.class.getResourceAsStream(classpathResource)) {
            if (stream == null) {
                log.warn("Tokenizer resource '{}' not found on classpath; using conservative heuristic fallback.",
                        classpathResource);
                return null;
            }
            Map<String, String> options = Map.of(
                    "padding", "false",
                    "truncation", "false"
            );
            HuggingFaceTokenizer loaded = HuggingFaceTokenizer.newInstance(stream, options);
            log.debug("Loaded HuggingFace WordPiece tokenizer from '{}'", classpathResource);
            return loaded;
        } catch (Exception ex) {
            log.warn("Failed to initialize HuggingFace WordPiece tokenizer from '{}': {}. Using fallback.",
                    classpathResource, ex.getMessage());
            return null;
        }
    }

    /**
     * Returns the number of WordPiece tokens (without special [CLS]/[SEP] tokens) in {@code text}.
     */
    public int countTokens(String text) {
        if (text == null || text.isBlank()) {
            return 0;
        }
        if (tokenizer != null && !closed.get()) {
            return tokenizer.encode(text, false, false).getTokens().length;
        }
        return estimateFallbackTokens(text);
    }

    public boolean isUsingNativeTokenizer() {
        return tokenizer != null && !closed.get();
    }

    static int estimateFallbackTokens(String text) {
        int count = 0;
        Matcher matcher = FALLBACK_TOKEN_PATTERN.matcher(text);
        while (matcher.find()) {
            String token = matcher.group();
            if (token.length() <= 6) {
                count += 1;
            } else {
                count += (token.length() + 4) / 5;
            }
        }
        return Math.max(1, count);
    }

    @PreDestroy
    @Override
    public void close() {
        if (closed.compareAndSet(false, true) && tokenizer != null) {
            try {
                tokenizer.close();
            } catch (Exception ex) {
                log.warn("Error closing HuggingFaceTokenizer native resource: {}", ex.getMessage());
            }
        }
    }
}
