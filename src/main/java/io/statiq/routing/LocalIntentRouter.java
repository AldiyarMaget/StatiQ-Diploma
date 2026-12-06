package io.statiq.routing;

import io.statiq.embedding.EmbeddingInputType;
import io.statiq.embedding.OnnxEmbeddingService;
import jakarta.annotation.PostConstruct;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.TimeUnit;

/**
 * Pre-retrieval semantic intent router combining in-memory cosine similarity against
 * E5-Small-v2 domain anchor embeddings with collision-safe keyword guards (FR-03).
 *
 * <p>When conflicting keyword triggers from multiple domains appear in the same query,
 * static keyword overrides are disabled and routing defers strictly to vector cosine proximity.
 */
@Service
public class LocalIntentRouter {

    private static final Logger log = LoggerFactory.getLogger(LocalIntentRouter.class);
    private static final double KEYWORD_GUARD_BONUS = 0.15;

    private static final Map<UserIntent, List<String>> DOMAIN_ANCHORS = buildDomainAnchors();
    private static final Map<UserIntent, List<String>> KEYWORD_MARKERS = buildKeywordMarkers();

    private final OnnxEmbeddingService embeddingService;
    private final Map<UserIntent, List<float[]>> cachedAnchorVectors = new EnumMap<>(UserIntent.class);

    public LocalIntentRouter(OnnxEmbeddingService embeddingService) {
        this.embeddingService = Objects.requireNonNull(embeddingService, "embeddingService must not be null");
    }

    @PostConstruct
    public void init() {
        cachedAnchorVectors.clear();
        for (Map.Entry<UserIntent, List<String>> entry : DOMAIN_ANCHORS.entrySet()) {
            List<float[]> vectors = embeddingService.embedAll(entry.getValue(), EmbeddingInputType.QUERY);
            cachedAnchorVectors.put(entry.getKey(), Collections.unmodifiableList(vectors));
        }
        log.info("Initialized LocalIntentRouter with {} pre-computed domain anchor clusters",
                cachedAnchorVectors.size());
    }

    /**
     * Classifies the incoming query using a single ONNX query embedding pass.
     */
    public RoutingResult route(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question must not be blank");
        }

        if (cachedAnchorVectors.isEmpty()) {
            init();
        }

        long startNanos = System.nanoTime();
        float[] queryEmbedding = embeddingService.embedQuery(question);

        Map<UserIntent, Double> rawScores = scoreAgainstAnchors(queryEmbedding);
        Set<UserIntent> matchedDomains = detectMatchedKeywordDomains(question);

        Map<UserIntent, Double> effectiveScores = new EnumMap<>(rawScores);
        if (matchedDomains.size() == 1) {
            UserIntent guardedIntent = matchedDomains.iterator().next();
            double boosted = effectiveScores.getOrDefault(guardedIntent, 0.0) + KEYWORD_GUARD_BONUS;
            effectiveScores.put(guardedIntent, boosted);
            log.debug("Applied unambiguous keyword guard bonus (+{}) to {}", KEYWORD_GUARD_BONUS, guardedIntent);
        } else if (matchedDomains.size() >= 2) {
            log.debug("Keyword collision across domains {}; deferring purely to vector cosine similarity",
                    matchedDomains);
        }

        UserIntent winner = selectHighestScoringIntent(effectiveScores);
        double confidence = Math.min(1.0, Math.max(0.0, effectiveScores.getOrDefault(winner, 0.0)));
        long latencyMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startNanos);

        log.debug("Routed query to {} (confidence={}, rawScores={}, matchedDomains={}, latency={}ms)",
                winner, String.format(Locale.ROOT, "%.4f", confidence), rawScores, matchedDomains, latencyMs);

        return new RoutingResult(winner, queryEmbedding, confidence, latencyMs);
    }

    Map<UserIntent, Double> scoreAgainstAnchors(float[] queryEmbedding) {
        Map<UserIntent, Double> scores = new EnumMap<>(UserIntent.class);
        for (UserIntent intent : UserIntent.values()) {
            List<float[]> anchors = cachedAnchorVectors.getOrDefault(intent, List.of());
            double maxSimilarity = -1.0;
            for (float[] anchor : anchors) {
                double similarity = cosineSimilarity(queryEmbedding, anchor);
                if (similarity > maxSimilarity) {
                    maxSimilarity = similarity;
                }
            }
            scores.put(intent, maxSimilarity);
        }
        return scores;
    }

    public Set<UserIntent> detectMatchedKeywordDomains(String question) {
        if (question == null || question.isBlank()) {
            return EnumSet.noneOf(UserIntent.class);
        }
        String lower = question.toLowerCase(Locale.ROOT);
        Set<UserIntent> matched = EnumSet.noneOf(UserIntent.class);
        for (Map.Entry<UserIntent, List<String>> entry : KEYWORD_MARKERS.entrySet()) {
            for (String marker : entry.getValue()) {
                if (matchesMarker(lower, marker)) {
                    matched.add(entry.getKey());
                    break;
                }
            }
        }
        return matched;
    }

    private static boolean matchesMarker(String lowerQuestion, String marker) {
        if (marker.length() <= 4 && Character.isLetterOrDigit(marker.charAt(0))) {
            return java.util.regex.Pattern.compile("(?<![\\p{L}\\p{N}])" + java.util.regex.Pattern.quote(marker) + "(?![\\p{L}\\p{N}])")
                    .matcher(lowerQuestion)
                    .find();
        }
        return lowerQuestion.contains(marker);
    }

    public static double cosineSimilarity(float[] vectorA, float[] vectorB) {
        if (vectorA == null || vectorB == null || vectorA.length != vectorB.length || vectorA.length == 0) {
            return 0.0;
        }
        double dotProduct = 0.0;
        double normA = 0.0;
        double normB = 0.0;
        for (int i = 0; i < vectorA.length; i++) {
            dotProduct += (double) vectorA[i] * vectorB[i];
            normA += (double) vectorA[i] * vectorA[i];
            normB += (double) vectorB[i] * vectorB[i];
        }
        double denominator = Math.sqrt(normA) * Math.sqrt(normB);
        return denominator == 0.0 ? 0.0 : dotProduct / denominator;
    }

    private static UserIntent selectHighestScoringIntent(Map<UserIntent, Double> scores) {
        UserIntent winner = UserIntent.PROCESS_GUIDELINE;
        double bestScore = Double.NEGATIVE_INFINITY;
        for (UserIntent intent : UserIntent.values()) {
            double score = scores.getOrDefault(intent, Double.NEGATIVE_INFINITY);
            if (score > bestScore) {
                bestScore = score;
                winner = intent;
            }
        }
        return winner;
    }

    private static Map<UserIntent, List<String>> buildDomainAnchors() {
        Map<UserIntent, List<String>> anchors = new EnumMap<>(UserIntent.class);

        anchors.put(UserIntent.API_REQUEST, List.of(
                "REST API endpoint URL HTTP POST GET method path parameters",
                "OpenAPI Swagger specification JSON request body schema payload",
                "X-Idempotency-Key header HTTP 201 400 422 response status codes",
                "какой эндпоинт api swagger json схема параметров http запрос"
        ));

        anchors.put(UserIntent.ROLES_AND_ACCESS, List.of(
                "RBAC role-based access control permissions matrix authorization",
                "OPERATIONAL_USER INTEGRATION_ANALYST REGISTRY_ADMIN AUDITOR privileges",
                "which user roles are allowed or denied access to submit or audit",
                "роли права доступа полномочия матрица распределения прав пользователей"
        ));

        anchors.put(UserIntent.PROCESS_GUIDELINE, List.of(
                "reporting package submission workflow lifecycle steps and state transitions",
                "how to transition from Draft 010 to Validation and Approved 020",
                "remediation steps when Error 104 Resubmit occurs during package validation",
                "пошаговая инструкция отправки пакета порядок статусов 010 020 ошибка 104"
        ));

        anchors.put(UserIntent.METHODOLOGY_REGULATION, List.of(
                "Article 4.2 accounting balance indicator precision and decimal rounding rules",
                "trial balance ledger reconciliation inter-company eliminations and foreign currency translation",
                "ISO-4217 currency code non-negative metricValue and indicator taxonomy mapping",
                "методология статья 4.2 правила округления показателей сверка баланса валютный курс"
        ));

        return Collections.unmodifiableMap(anchors);
    }

    private static Map<UserIntent, List<String>> buildKeywordMarkers() {
        Map<UserIntent, List<String>> markers = new EnumMap<>(UserIntent.class);

        markers.put(UserIntent.API_REQUEST, List.of(
                "api", "endpoint", "swagger", "openapi", "json", "schema",
                "request body", "response body", "x-idempotency-key", "/api/",
                "эндпоинт", "апи", "схема json"
        ));

        markers.put(UserIntent.ROLES_AND_ACCESS, List.of(
                "rbac", "role", "roles", "permission", "permissions", "access matrix",
                "privilege", "privileges", "operational_user", "integration_analyst",
                "registry_admin", "auditor", "separation of duties",
                "роль", "роли", "права доступа", "полномочия", "матрица доступа"
        ));

        markers.put(UserIntent.PROCESS_GUIDELINE, List.of(
                "draft 010", "approved 020", "error 104", "status 104", "resubmit",
                "lifecycle", "workflow", "dry-run", "submission portal", "remediation",
                "жизненный цикл", "статус 010", "статус 020", "ошибка 104", "порядок статусов"
        ));

        markers.put(UserIntent.METHODOLOGY_REGULATION, List.of(
                "article 4.2", "decimal", "rounding", "iso-4217", "reconciliation",
                "trial balance", "foreign currency", "exchange rate", "metricvalue",
                "indicatorcode", "ledger", "taxonomy",
                "статья 4.2", "округлен", "сверка баланса", "методолог", "показател"
        ));

        return Collections.unmodifiableMap(markers);
    }
}
