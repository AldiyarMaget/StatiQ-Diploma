package io.statiq.routing;

import dev.langchain4j.model.embedding.onnx.e5smallv2q.E5SmallV2QuantizedEmbeddingModel;
import io.statiq.embedding.EmbeddingInputType;
import io.statiq.embedding.EmbeddingProperties;
import io.statiq.embedding.OnnxEmbeddingService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Method;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class LocalIntentRouterTest {

    private static OnnxEmbeddingService sharedEmbeddingService;

    private OnnxEmbeddingService localServiceToShutdown;

    @BeforeAll
    static void initSharedOnnx() throws Exception {
        var constructor = OnnxEmbeddingService.class.getDeclaredConstructor(
                dev.langchain4j.model.embedding.EmbeddingModel.class,
                EmbeddingProperties.class
        );
        constructor.setAccessible(true);
        sharedEmbeddingService = constructor.newInstance(
                new E5SmallV2QuantizedEmbeddingModel(),
                new EmbeddingProperties()
        );
    }

    @AfterEach
    void tearDown() {
        if (localServiceToShutdown != null) {
            localServiceToShutdown.shutdown();
            localServiceToShutdown = null;
        }
    }

    @Test
    void classifiesAllFourDomainIntentsUsingRealOnnxEmbeddings() {
        LocalIntentRouter router = new LocalIntentRouter(sharedEmbeddingService);
        router.init();

        RoutingResult apiResult = router.route("What is the POST /api/v1/packages/submit endpoint and JSON schema?");
        RoutingResult rolesResult = router.route("Which permissions does OPERATIONAL_USER have in the RBAC access matrix?");
        RoutingResult processResult = router.route("How do I transition a package from Draft 010 and resolve Error 104?");
        RoutingResult methodologyResult = router.route("What are Article 4.2 decimal rounding and ISO-4217 currency translation rules?");

        assertThat(apiResult.intent()).isEqualTo(UserIntent.API_REQUEST);
        assertThat(rolesResult.intent()).isEqualTo(UserIntent.ROLES_AND_ACCESS);
        assertThat(processResult.intent()).isEqualTo(UserIntent.PROCESS_GUIDELINE);
        assertThat(methodologyResult.intent()).isEqualTo(UserIntent.METHODOLOGY_REGULATION);

        assertThat(apiResult.queryEmbedding()).hasSize(384);
        assertThat(apiResult.confidence()).isBetween(0.5, 1.0);
    }

    @Test
    void resolvesMultiDomainKeywordCollisionByCosineSimilarityWithoutOverride() {
        OnnxEmbeddingService mockEmbedding = mock(OnnxEmbeddingService.class);

        // Deterministic unit vectors for the 4 anchor clusters
        float[] apiAnchor = basisVector(0);
        float[] rolesAnchor = basisVector(1);
        float[] processAnchor = basisVector(2);
        float[] methodologyAnchor = basisVector(3);

        when(mockEmbedding.embedAll(anyList(), eq(EmbeddingInputType.QUERY)))
                .thenReturn(List.of(apiAnchor))
                .thenReturn(List.of(rolesAnchor))
                .thenReturn(List.of(processAnchor))
                .thenReturn(List.of(methodologyAnchor));

        // Query triggers BOTH ROLES_AND_ACCESS ("role", "permissions") and API_REQUEST ("api", "endpoint")
        String collisionQuery = "Which role permissions are allowed for the REST API endpoint?";

        // Cosine proximity strongly favors API_REQUEST (0.90 vs 0.40 for ROLES_AND_ACCESS).
        // Because of collision, keyword guard must NOT force ROLES_AND_ACCESS or add bonus.
        float[] queryVectorFavoringApi = new float[384];
        queryVectorFavoringApi[0] = 0.90f;
        queryVectorFavoringApi[1] = 0.40f;
        when(mockEmbedding.embedQuery(collisionQuery)).thenReturn(queryVectorFavoringApi);

        LocalIntentRouter router = new LocalIntentRouter(mockEmbedding);
        router.init();

        Set<UserIntent> matchedDomains = router.detectMatchedKeywordDomains(collisionQuery);
        assertThat(matchedDomains).containsExactlyInAnyOrder(UserIntent.API_REQUEST, UserIntent.ROLES_AND_ACCESS);

        RoutingResult result = router.route(collisionQuery);
        assertThat(result.intent()).isEqualTo(UserIntent.API_REQUEST);

        // Now reverse cosine proximity so ROLES_AND_ACCESS wins strictly on cosine similarity
        float[] queryVectorFavoringRoles = new float[384];
        queryVectorFavoringRoles[0] = 0.35f;
        queryVectorFavoringRoles[1] = 0.93f;
        when(mockEmbedding.embedQuery(collisionQuery)).thenReturn(queryVectorFavoringRoles);

        RoutingResult reversedResult = router.route(collisionQuery);
        assertThat(reversedResult.intent()).isEqualTo(UserIntent.ROLES_AND_ACCESS);
    }

    @Test
    void collisionOnRealEmbeddingsMatchesRawCosineWinner() {
        LocalIntentRouter router = new LocalIntentRouter(sharedEmbeddingService);
        router.init();

        String collisionQuery = "What role permissions are required to call the JSON API endpoint?";
        Set<UserIntent> matchedDomains = router.detectMatchedKeywordDomains(collisionQuery);
        assertThat(matchedDomains).hasSizeGreaterThanOrEqualTo(2);

        RoutingResult result = router.route(collisionQuery);
        Map<UserIntent, Double> rawScores = router.scoreAgainstAnchors(result.queryEmbedding());

        UserIntent rawCosineWinner = rawScores.entrySet().stream()
                .max(Map.Entry.comparingByValue())
                .orElseThrow()
                .getKey();

        assertThat(result.intent()).isEqualTo(rawCosineWinner);
    }

    @Test
    void embedsIncomingQueryExactlyOncePerRouteInvocation() throws Exception {
        var constructor = OnnxEmbeddingService.class.getDeclaredConstructor(
                dev.langchain4j.model.embedding.EmbeddingModel.class,
                EmbeddingProperties.class
        );
        constructor.setAccessible(true);
        localServiceToShutdown = spy(constructor.newInstance(
                new E5SmallV2QuantizedEmbeddingModel(),
                new EmbeddingProperties()
        ));

        LocalIntentRouter router = new LocalIntentRouter(localServiceToShutdown);
        router.init();

        org.mockito.Mockito.clearInvocations(localServiceToShutdown);

        String query = "How to remediate Error 104 after Draft 010 validation?";
        RoutingResult result = router.route(query);

        assertThat(result.queryEmbedding()).hasSize(384);
        verify(localServiceToShutdown, times(1)).embedQuery(query);
        verify(localServiceToShutdown, times(1)).embed(query, EmbeddingInputType.QUERY);
        verify(localServiceToShutdown, never()).embedPassage(anyString());
        verify(localServiceToShutdown, never()).embedAll(anyList(), any());
    }

    private static float[] basisVector(int index) {
        float[] v = new float[384];
        v[index] = 1.0f;
        return v;
    }
}
