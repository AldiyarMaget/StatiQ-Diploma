package io.statiq.api;

import io.statiq.embedding.OnnxEmbeddingService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * System readiness, health, and vector index telemetry endpoints.
 */
@RestController
@RequestMapping("/api")
@CrossOrigin(origins = "${statiq.cors.allowed-origins:http://localhost:5173,http://localhost:3000}")
public class SystemController {

    private static final Logger log = LoggerFactory.getLogger(SystemController.class);
    private static final String SERVICE_NAME = "statiq-core";

    private static final String PGVECTOR_EXTENSION_SQL =
            "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')";

    private static final String EMBEDDING_STATS_SQL =
            "SELECT COUNT(*) AS segments_indexed, COUNT(DISTINCT source_file) AS documents_loaded "
                    + "FROM statiq_embeddings";

    private final JdbcTemplate jdbcTemplate;
    private final OnnxEmbeddingService embeddingService;

    public SystemController(JdbcTemplate jdbcTemplate, OnnxEmbeddingService embeddingService) {
        this.jdbcTemplate = jdbcTemplate;
        this.embeddingService = embeddingService;
    }

    @GetMapping("/health")
    public ResponseEntity<HealthResponse> health() {
        return ResponseEntity.ok(new HealthResponse("UP", SERVICE_NAME));
    }

    @GetMapping("/status")
    public ResponseEntity<SystemStatusResponse> status() {
        try {
            Boolean pgvectorEnabled = jdbcTemplate.queryForObject(PGVECTOR_EXTENSION_SQL, Boolean.class);
            boolean vectorReady = Boolean.TRUE.equals(pgvectorEnabled);

            IndexStats stats = jdbcTemplate.queryForObject(
                    EMBEDDING_STATS_SQL,
                    (rs, rowNum) -> new IndexStats(
                            rs.getLong("documents_loaded"),
                            rs.getLong("segments_indexed")
                    )
            );
            long documentsLoaded = stats != null ? stats.documentsLoaded() : 0L;
            long segmentsIndexed = stats != null ? stats.segmentsIndexed() : 0L;

            if (!vectorReady) {
                return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                        .body(new SystemStatusResponse(
                                "degraded",
                                "UP",
                                false,
                                embeddingService.getModelName(),
                                embeddingService.getDimension(),
                                documentsLoaded,
                                segmentsIndexed
                        ));
            }

            return ResponseEntity.ok(new SystemStatusResponse(
                    "ready",
                    "UP",
                    true,
                    embeddingService.getModelName(),
                    embeddingService.getDimension(),
                    documentsLoaded,
                    segmentsIndexed
            ));
        } catch (DataAccessException ex) {
            log.warn("Database status check failed: {}", ex.getMessage());
            return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                    .body(new SystemStatusResponse(
                            "degraded",
                            "DOWN",
                            false,
                            embeddingService.getModelName(),
                            embeddingService.getDimension(),
                            0L,
                            0L
                    ));
        }
    }

    private record IndexStats(long documentsLoaded, long segmentsIndexed) {
    }
}
