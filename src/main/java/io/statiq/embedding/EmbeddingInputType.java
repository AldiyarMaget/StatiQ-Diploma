package io.statiq.embedding;

/**
 * Distinguishes query vectors from indexed passage vectors for E5 embedding prefixes.
 */
public enum EmbeddingInputType {
    QUERY,
    PASSAGE
}
