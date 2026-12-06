package io.statiq.ingestion;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.statiq.embedding.OnnxEmbeddingService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.stream.Stream;

/**
 * Orchestrates corpus discovery, AST/Markdown chunking, platform-thread batch vectorization,
 * and idempotent ACID persistence into {@code statiq_embeddings} (NFR-02).
 */
@Service
public class IngestionService {

    private static final Logger log = LoggerFactory.getLogger(IngestionService.class);

    private static final String DELETE_BY_SOURCE_SQL =
            "DELETE FROM statiq_embeddings WHERE source_file = ?";

    private static final String INSERT_EMBEDDING_SQL =
            "INSERT INTO statiq_embeddings "
                    + "(id, source_file, doc_type, section_path, content, metadata, embedding) "
                    + "VALUES (?, ?, ?, ?, ?, CAST(? AS jsonb), CAST(? AS vector))";

    private final SwaggerSplitter swaggerSplitter;
    private final DocumentIndexer documentIndexer;
    private final OnnxEmbeddingService embeddingService;
    private final JdbcTemplate jdbcTemplate;
    private final ObjectMapper objectMapper;
    private final IngestionProperties properties;

    public IngestionService(
            SwaggerSplitter swaggerSplitter,
            DocumentIndexer documentIndexer,
            OnnxEmbeddingService embeddingService,
            JdbcTemplate jdbcTemplate,
            ObjectMapper objectMapper,
            IngestionProperties properties
    ) {
        this.swaggerSplitter = swaggerSplitter;
        this.documentIndexer = documentIndexer;
        this.embeddingService = embeddingService;
        this.jdbcTemplate = jdbcTemplate;
        this.objectMapper = objectMapper;
        this.properties = properties;
    }

    @Transactional
    public IngestionSummary ingestConfiguredDirectory() throws IOException {
        Path root = Path.of(properties.getDocumentsPath()).toAbsolutePath().normalize();
        return ingestDirectoryInternal(root);
    }

    @Transactional
    public IngestionSummary ingestDirectory(Path directory) throws IOException {
        Objects.requireNonNull(directory, "directory must not be null");
        return ingestDirectoryInternal(directory.toAbsolutePath().normalize());
    }

    private IngestionSummary ingestDirectoryInternal(Path root) throws IOException {
        if (!Files.exists(root)) {
            log.warn("Documents directory '{}' does not exist; skipping ingestion.", root);
            return new IngestionSummary(0, 0, Map.of());
        }
        if (!Files.isDirectory(root)) {
            throw new IllegalArgumentException("Configured documents path is not a directory: " + root);
        }

        List<Path> files;
        try (Stream<Path> walk = Files.walk(root)) {
            files = walk.filter(Files::isRegularFile)
                    .sorted()
                    .toList();
        }

        List<IngestedChunk> allChunks = new ArrayList<>();
        Map<String, Integer> segmentsBySource = new LinkedHashMap<>();

        for (Path file : files) {
            String sourceFile = normalizeSourceFile(root, file);
            List<IngestedChunk> fileChunks = parseFile(file, sourceFile);
            if (!fileChunks.isEmpty()) {
                allChunks.addAll(fileChunks);
                segmentsBySource.put(sourceFile, fileChunks.size());
            }
        }

        if (allChunks.isEmpty()) {
            log.info("No supported OpenAPI or Markdown documents found in '{}'.", root);
            return new IngestionSummary(0, 0, Map.of());
        }

        List<float[]> vectors = embedInBatches(allChunks);

        for (String sourceFile : segmentsBySource.keySet()) {
            jdbcTemplate.update(DELETE_BY_SOURCE_SQL, sourceFile);
        }

        List<Object[]> batchArgs = new ArrayList<>(allChunks.size());
        for (int i = 0; i < allChunks.size(); i++) {
            IngestedChunk chunk = allChunks.get(i);
            batchArgs.add(new Object[]{
                    UUID.randomUUID(),
                    chunk.sourceFile(),
                    chunk.docType(),
                    chunk.sectionPath(),
                    chunk.content(),
                    serializeMetadata(chunk.metadata()),
                    formatVectorLiteral(vectors.get(i))
            });
        }

        jdbcTemplate.batchUpdate(INSERT_EMBEDDING_SQL, batchArgs);

        log.info("Ingestion complete: {} documents loaded, {} segments indexed from '{}'",
                segmentsBySource.size(), allChunks.size(), root);
        return new IngestionSummary(segmentsBySource.size(), allChunks.size(), segmentsBySource);
    }

    private List<IngestedChunk> parseFile(Path file, String sourceFile) throws IOException {
        String lower = file.getFileName().toString().toLowerCase(Locale.ROOT);
        if (lower.endsWith(".md")) {
            return documentIndexer.indexMarkdown(file, sourceFile);
        }
        if ((lower.endsWith(".yaml") || lower.endsWith(".yml") || lower.endsWith(".json"))
                && swaggerSplitter.isOpenApiFile(file)) {
            return swaggerSplitter.split(file, sourceFile);
        }
        log.debug("Skipping unsupported or non-OpenAPI file '{}'", sourceFile);
        return List.of();
    }

    private List<float[]> embedInBatches(List<IngestedChunk> chunks) {
        int batchSize = Math.max(1, properties.getBatchSize());
        List<float[]> vectors = new ArrayList<>(chunks.size());

        for (int offset = 0; offset < chunks.size(); offset += batchSize) {
            int end = Math.min(offset + batchSize, chunks.size());
            List<String> passages = new ArrayList<>(end - offset);
            for (int i = offset; i < end; i++) {
                passages.add(chunks.get(i).content());
            }
            vectors.addAll(embeddingService.embedPassages(passages));
        }

        if (vectors.size() != chunks.size()) {
            throw new IllegalStateException(
                    "Embedding count mismatch: expected " + chunks.size() + " vectors, got " + vectors.size()
            );
        }
        return vectors;
    }

    private String serializeMetadata(Map<String, Object> metadata) {
        try {
            return objectMapper.writeValueAsString(metadata == null ? Map.of() : metadata);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Failed to serialize chunk metadata as JSON", ex);
        }
    }

    static String formatVectorLiteral(float[] vector) {
        Objects.requireNonNull(vector, "vector must not be null");
        StringBuilder sb = new StringBuilder(vector.length * 10 + 2);
        sb.append('[');
        for (int i = 0; i < vector.length; i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(String.format(Locale.ROOT, "%s", Float.toString(vector[i])));
        }
        sb.append(']');
        return sb.toString();
    }

    private static String normalizeSourceFile(Path root, Path file) {
        return root.relativize(file).toString().replace('\\', '/');
    }

    public record IngestionSummary(
            int documentsLoaded,
            int segmentsIndexed,
            Map<String, Integer> segmentsBySource
    ) {
    }
}
