package io.statiq.ingestion;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

/**
 * Immutable representation of an ingested document chunk ready for vectorization and persistence.
 */
public record IngestedChunk(
        String sourceFile,
        String docType,
        String sectionPath,
        String content,
        Map<String, Object> metadata
) {

    public IngestedChunk {
        Objects.requireNonNull(sourceFile, "sourceFile must not be null");
        Objects.requireNonNull(docType, "docType must not be null");
        Objects.requireNonNull(content, "content must not be null");
        metadata = metadata == null
                ? Map.of()
                : Collections.unmodifiableMap(new LinkedHashMap<>(metadata));
    }
}
