package io.statiq.retrieval;

import io.statiq.ingestion.DocumentIndexer;
import io.statiq.ingestion.SwaggerSplitter;
import io.statiq.routing.LocalIntentRouter;
import io.statiq.routing.RoutingResult;
import io.statiq.routing.UserIntent;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;

/**
 * Hybrid sparse-dense retrieval engine using parallel PostgreSQL pgvector (HNSW cosine) and
 * GIN full-text ({@code tsvector}) queries fused via Reciprocal Rank Fusion (RRF) with dynamic
 * OpenAPI penalty/boost re-scoring (FR-04, NFR-01).
 */
@Service
public class RetrievalService {

    private static final Logger log = LoggerFactory.getLogger(RetrievalService.class);

    private static final String DENSE_SEARCH_SQL = """
            SELECT id, source_file, doc_type, section_path, content,
                   1.0 - (embedding <=> CAST(? AS vector)) AS score
            FROM statiq_embeddings
            ORDER BY embedding <=> CAST(? AS vector) ASC, id ASC
            LIMIT ?
            """;

    private static final String LEXICAL_SEARCH_SQL = """
            WITH q AS (
                SELECT plainto_tsquery('simple', ?) AS strict_q,
                       CASE WHEN ? = '' THEN ''::tsquery ELSE to_tsquery('simple', ?) END AS broad_q
            )
            SELECT e.id, e.source_file, e.doc_type, e.section_path, e.content,
                   (COALESCE(ts_rank_cd(e.tsv, q.strict_q), 0.0) * 2.0
                    + COALESCE(ts_rank_cd(e.tsv, q.broad_q), 0.0)) AS score
            FROM statiq_embeddings e, q
            WHERE (q.strict_q <> ''::tsquery AND e.tsv @@ q.strict_q)
               OR (q.broad_q <> ''::tsquery AND e.tsv @@ q.broad_q)
            ORDER BY score DESC, e.id ASC
            LIMIT ?
            """;

    private static final Set<String> STOP_WORDS = Set.of(
            "the", "and", "for", "with", "what", "how", "when", "where", "who", "why",
            "are", "is", "was", "were", "in", "on", "to", "of", "do", "does", "did",
            "can", "could", "should", "would", "if", "from", "that", "this", "these",
            "those", "into", "about", "which", "have", "has", "had", "will", "not",
            "как", "что", "где", "кто", "при", "для", "или", "если", "это", "по",
            "на", "из", "не", "ли", "чем", "какой", "какие", "когда", "можно"
    );

    private static final Pattern NON_ALNUM_PATTERN = Pattern.compile("[^\\p{L}\\p{N}]+");
    private static final Pattern API_WORD_PATTERN = Pattern.compile(
            "(?<![\\p{L}\\p{N}])(api|endpoint|swagger|openapi|json|schema|http|get|post|put|delete|patch|curl|payload|header)(?![\\p{L}\\p{N}])"
    );

    private final JdbcTemplate jdbcTemplate;
    private final RetrievalProperties properties;
    private final LocalIntentRouter intentRouter;
    private final ExecutorService parallelQueryExecutor;

    public RetrievalService(
            JdbcTemplate jdbcTemplate,
            RetrievalProperties properties,
            LocalIntentRouter intentRouter
    ) {
        this.jdbcTemplate = Objects.requireNonNull(jdbcTemplate, "jdbcTemplate must not be null");
        this.properties = Objects.requireNonNull(properties, "properties must not be null");
        this.intentRouter = Objects.requireNonNull(intentRouter, "intentRouter must not be null");
        this.parallelQueryExecutor = Executors.newVirtualThreadPerTaskExecutor();
    }

    /**
     * Convenience entry point that performs semantic routing once and executes hybrid retrieval.
     */
    public RetrievalResult retrieve(String query) {
        RoutingResult routing = intentRouter.route(query);
        return retrieve(query, routing);
    }

    /**
     * Executes parallel dense + lexical retrieval reusing the pre-computed query embedding from
     * {@link LocalIntentRouter} (zero double-embedding).
     */
    public RetrievalResult retrieve(String query, RoutingResult routingResult) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("query must not be blank");
        }
        Objects.requireNonNull(routingResult, "routingResult must not be null");

        long startNanos = System.nanoTime();
        String vectorLiteral = formatVectorLiteral(routingResult.queryEmbedding());
        String broadTsQuery = buildBroadOrTsQuery(query);
        int candidateLimit = Math.max(1, properties.getCandidateLimit());

        CompletableFuture<List<CandidateRow>> denseFuture = CompletableFuture.supplyAsync(
                () -> executeDenseSearch(vectorLiteral, candidateLimit),
                parallelQueryExecutor
        );
        CompletableFuture<List<CandidateRow>> lexicalFuture = CompletableFuture.supplyAsync(
                () -> executeLexicalSearch(query, broadTsQuery, candidateLimit),
                parallelQueryExecutor
        );

        List<CandidateRow> denseRows;
        List<CandidateRow> lexicalRows;
        try {
            CompletableFuture.allOf(denseFuture, lexicalFuture).join();
            denseRows = denseFuture.get();
            lexicalRows = lexicalFuture.get();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted during parallel hybrid retrieval", ex);
        } catch (ExecutionException ex) {
            Throwable cause = ex.getCause() != null ? ex.getCause() : ex;
            throw new IllegalStateException("Hybrid retrieval query failed", cause);
        }

        List<RetrievedChunk> fused = fuseAndRank(
                query,
                routingResult.intent(),
                denseRows,
                lexicalRows
        );

        List<String> sources = fused.stream()
                .map(RetrievedChunk::sourceFile)
                .filter(Objects::nonNull)
                .distinct()
                .toList();

        long latencyMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startNanos);
        log.debug("Hybrid retrieval completed in {}ms (intent={}, denseHits={}, lexicalHits={}, returned={})",
                latencyMs, routingResult.intent(), denseRows.size(), lexicalRows.size(), fused.size());

        return new RetrievalResult(routingResult.intent(), fused, sources, latencyMs);
    }

    private List<CandidateRow> executeDenseSearch(String vectorLiteral, int limit) {
        return jdbcTemplate.query(
                DENSE_SEARCH_SQL,
                (rs, rowNum) -> new CandidateRow(
                        rs.getObject("id", UUID.class),
                        rs.getString("source_file"),
                        rs.getString("doc_type"),
                        rs.getString("section_path"),
                        rs.getString("content"),
                        rs.getDouble("score")
                ),
                vectorLiteral,
                vectorLiteral,
                limit
        );
    }

    private List<CandidateRow> executeLexicalSearch(String rawQuery, String broadTsQuery, int limit) {
        return jdbcTemplate.query(
                LEXICAL_SEARCH_SQL,
                (rs, rowNum) -> new CandidateRow(
                        rs.getObject("id", UUID.class),
                        rs.getString("source_file"),
                        rs.getString("doc_type"),
                        rs.getString("section_path"),
                        rs.getString("content"),
                        rs.getDouble("score")
                ),
                rawQuery,
                broadTsQuery,
                broadTsQuery,
                limit
        );
    }

    List<RetrievedChunk> fuseAndRank(
            String query,
            UserIntent intent,
            List<CandidateRow> denseRows,
            List<CandidateRow> lexicalRows
    ) {
        Map<UUID, CandidateAccumulator> byId = new LinkedHashMap<>();

        for (int i = 0; i < denseRows.size(); i++) {
            CandidateRow row = denseRows.get(i);
            CandidateAccumulator acc = byId.computeIfAbsent(row.id(), ignored -> new CandidateAccumulator(row));
            acc.denseRank = i + 1;
            acc.denseScore = row.score();
        }

        for (int i = 0; i < lexicalRows.size(); i++) {
            CandidateRow row = lexicalRows.get(i);
            CandidateAccumulator acc = byId.computeIfAbsent(row.id(), ignored -> new CandidateAccumulator(row));
            acc.lexicalRank = i + 1;
            acc.lexicalScore = row.score();
        }

        boolean apiOriented = intent == UserIntent.API_REQUEST || hasExplicitApiMarkers(query);
        int rrfK = Math.max(1, properties.getRrfK());
        double minDenseSim = properties.getMinDenseSimilarity();

        List<RetrievedChunk> scored = new ArrayList<>(byId.size());
        for (CandidateAccumulator acc : byId.values()) {
            // Exclude dense-only low-similarity noise when there was no lexical hit
            if (acc.lexicalRank == null && acc.denseScore != null && acc.denseScore < minDenseSim) {
                continue;
            }

            double rrfScore = 0.0;
            if (acc.denseRank != null) {
                rrfScore += 1.0 / (rrfK + acc.denseRank);
            }
            if (acc.lexicalRank != null) {
                rrfScore += 1.0 / (rrfK + acc.lexicalRank);
            }

            double multiplier = computeDomainMultiplier(acc.row.docType(), intent, apiOriented);
            double finalScore = rrfScore * multiplier;

            scored.add(new RetrievedChunk(
                    acc.row.id(),
                    acc.row.sourceFile(),
                    acc.row.docType(),
                    acc.row.sectionPath(),
                    acc.row.content(),
                    acc.denseScore,
                    acc.lexicalScore,
                    acc.denseRank,
                    acc.lexicalRank,
                    rrfScore,
                    finalScore
            ));
        }

        scored.sort(Comparator
                .comparingDouble(RetrievedChunk::finalScore).reversed()
                .thenComparing(Comparator.comparingDouble(RetrievedChunk::rrfScore).reversed())
                .thenComparing(chunk -> chunk.lexicalScore() != null ? chunk.lexicalScore() : Double.NEGATIVE_INFINITY, Comparator.reverseOrder())
                .thenComparing(chunk -> chunk.denseScore() != null ? chunk.denseScore() : Double.NEGATIVE_INFINITY, Comparator.reverseOrder())
        );

        int topK = Math.max(1, properties.getTopK());
        return scored.size() <= topK ? scored : scored.subList(0, topK);
    }

    private double computeDomainMultiplier(String docType, UserIntent intent, boolean apiOriented) {
        if (SwaggerSplitter.DOC_TYPE_OPENAPI.equals(docType)) {
            return apiOriented
                    ? properties.getSwaggerBoostMultiplier()
                    : properties.getSwaggerPenaltyMultiplier();
        }
        if (!apiOriented && intent == UserIntent.ROLES_AND_ACCESS && DocumentIndexer.DOC_TYPE_RBAC.equals(docType)) {
            return properties.getRbacBoostMultiplier();
        }
        return 1.0;
    }

    static boolean hasExplicitApiMarkers(String query) {
        if (query == null || query.isBlank()) {
            return false;
        }
        String lower = query.toLowerCase(Locale.ROOT);
        if (lower.contains("/api/") || lower.contains("эндпоинт") || lower.contains("апи")) {
            return true;
        }
        return API_WORD_PATTERN.matcher(lower).find();
    }

    /**
     * Strips all punctuation before building a disjunction tsquery over meaningful alphanumeric tokens,
     * preventing {@code PSQLException: syntax error in tsquery} while preserving exact codes like {@code 104}.
     */
    static String buildBroadOrTsQuery(String query) {
        if (query == null || query.isBlank()) {
            return "";
        }
        String sanitized = NON_ALNUM_PATTERN.matcher(query.toLowerCase(Locale.ROOT)).replaceAll(" ").trim();
        if (sanitized.isEmpty()) {
            return "";
        }

        Set<String> tokens = new LinkedHashSet<>();
        for (String token : sanitized.split("\\s+")) {
            if (token.length() < 2) {
                continue;
            }
            if (STOP_WORDS.contains(token)) {
                continue;
            }
            tokens.add(token);
        }
        return String.join(" | ", tokens);
    }

    private static String formatVectorLiteral(float[] vector) {
        Objects.requireNonNull(vector, "queryEmbedding must not be null");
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

    @PreDestroy
    public void shutdown() {
        parallelQueryExecutor.shutdown();
        try {
            if (!parallelQueryExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                parallelQueryExecutor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            parallelQueryExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    record CandidateRow(
            UUID id,
            String sourceFile,
            String docType,
            String sectionPath,
            String content,
            double score
    ) {
    }

    private static final class CandidateAccumulator {
        private final CandidateRow row;
        private Integer denseRank;
        private Integer lexicalRank;
        private Double denseScore;
        private Double lexicalScore;

        private CandidateAccumulator(CandidateRow row) {
            this.row = row;
        }
    }
}
