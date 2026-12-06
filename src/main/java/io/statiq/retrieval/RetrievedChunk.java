package io.statiq.retrieval;

import java.util.UUID;

/**
 * Ranked document segment returned by hybrid dense + lexical RRF retrieval.
 */
public record RetrievedChunk(
        UUID id,
        String sourceFile,
        String docType,
        String sectionPath,
        String content,
        Double denseScore,
        Double lexicalScore,
        Integer denseRank,
        Integer lexicalRank,
        double rrfScore,
        double finalScore
) {
}
