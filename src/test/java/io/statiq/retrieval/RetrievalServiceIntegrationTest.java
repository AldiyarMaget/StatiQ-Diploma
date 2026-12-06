package io.statiq.retrieval;

import io.statiq.embedding.EmbeddingInputType;
import io.statiq.embedding.OnnxEmbeddingService;
import io.statiq.ingestion.DocumentIndexer;
import io.statiq.ingestion.SwaggerSplitter;
import io.statiq.routing.LocalIntentRouter;
import io.statiq.routing.RoutingResult;
import io.statiq.routing.UserIntent;
import org.assertj.core.data.Offset;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

@SpringBootTest(properties = {
        "statiq.ingestion.on-startup=true",
        "statiq.ingestion.documents-path=./documents"
})
@Testcontainers
class RetrievalServiceIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>(
            DockerImageName.parse("pgvector/pgvector:pg16").asCompatibleSubstituteFor("postgres")
    )
            .withDatabaseName("statiq_retrieval_test")
            .withUsername("statiq")
            .withPassword("statiq");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private LocalIntentRouter intentRouter;

    @Autowired
    private RetrievalService retrievalService;

    @SpyBean
    private OnnxEmbeddingService embeddingService;

    @Test
    void retrievesError104AndDraft010InTop3ViaParallelHybridRrfSearch() {
        String error104Query = "How do I remediate Error 104: Resubmit from Draft 010?";
        RoutingResult errorRouting = intentRouter.route(error104Query);
        RetrievalResult errorResult = retrievalService.retrieve(error104Query, errorRouting);

        assertThat(errorResult.intent()).isEqualTo(UserIntent.PROCESS_GUIDELINE);
        assertThat(errorResult.chunks()).isNotEmpty();
        assertThat(errorResult.chunks().stream().limit(3))
                .anySatisfy(chunk -> {
                    assertThat(chunk.sourceFile()).isEqualTo("core-regulations.md");
                    assertThat(chunk.content()).contains("104");
                });

        String draft010Query = "What happens in Draft 010 before submitting to Validation?";
        RoutingResult draftRouting = intentRouter.route(draft010Query);
        RetrievalResult draftResult = retrievalService.retrieve(draft010Query, draftRouting);

        assertThat(draftResult.chunks().stream().limit(3))
                .anySatisfy(chunk -> {
                    assertThat(chunk.sourceFile()).isEqualTo("core-regulations.md");
                    assertThat(chunk.content()).contains("Draft 010");
                });
    }

    @Test
    void appliesSwaggerPenaltyForProcessQueriesAndSwaggerBoostForApiQueries() {
        String processQuery = "Explain Draft 010 and Error 104 remediation steps";
        RoutingResult processRouting = intentRouter.route(processQuery);
        RetrievalResult processResult = retrievalService.retrieve(processQuery, processRouting);

        assertThat(processResult.intent()).isEqualTo(UserIntent.PROCESS_GUIDELINE);
        assertThat(processResult.chunks()).isNotEmpty();
        assertThat(processResult.chunks().get(0).docType()).isEqualTo(DocumentIndexer.DOC_TYPE_REGULATION);

        processResult.chunks().stream()
                .filter(chunk -> SwaggerSplitter.DOC_TYPE_OPENAPI.equals(chunk.docType()))
                .forEach(openapiChunk -> assertThat(openapiChunk.finalScore())
                        .isCloseTo(openapiChunk.rrfScore() * 0.45, Offset.offset(1e-9)));

        String apiQuery = "What is the POST /api/v1/packages/submit endpoint JSON request schema and X-Idempotency-Key header?";
        RoutingResult apiRouting = intentRouter.route(apiQuery);
        RetrievalResult apiResult = retrievalService.retrieve(apiQuery, apiRouting);

        assertThat(apiResult.intent()).isEqualTo(UserIntent.API_REQUEST);
        assertThat(apiResult.chunks()).isNotEmpty();
        assertThat(apiResult.chunks().get(0).docType()).isEqualTo(SwaggerSplitter.DOC_TYPE_OPENAPI);
        assertThat(apiResult.chunks().get(0).sourceFile()).isEqualTo("reporting-gateway-api.yaml");
        assertThat(apiResult.chunks().get(0).finalScore())
                .isCloseTo(apiResult.chunks().get(0).rrfScore() * 1.25, Offset.offset(1e-9));
    }

    @Test
    void computesExactRrfFormulaAcrossDenseAndLexicalRanks() {
        UUID bothId = UUID.randomUUID();
        UUID denseOnlyId = UUID.randomUUID();
        UUID lexicalOnlyId = UUID.randomUUID();

        List<RetrievalService.CandidateRow> denseRows = List.of(
                new RetrievalService.CandidateRow(denseOnlyId, "core-regulations.md", "REGULATION_DOC", "Sec 1", "Dense 1", 0.91),
                new RetrievalService.CandidateRow(bothId, "core-regulations.md", "REGULATION_DOC", "Sec 2", "Both Error 104", 0.88)
        );
        List<RetrievalService.CandidateRow> lexicalRows = List.of(
                new RetrievalService.CandidateRow(bothId, "core-regulations.md", "REGULATION_DOC", "Sec 2", "Both Error 104", 0.95),
                new RetrievalService.CandidateRow(lexicalOnlyId, "core-regulations.md", "REGULATION_DOC", "Sec 3", "Lexical 104", 0.60)
        );

        List<RetrievedChunk> fused = retrievalService.fuseAndRank(
                "Error 104 remediation",
                UserIntent.PROCESS_GUIDELINE,
                denseRows,
                lexicalRows
        );

        assertThat(fused).hasSize(3);
        RetrievedChunk top = fused.get(0);
        assertThat(top.id()).isEqualTo(bothId);
        assertThat(top.denseRank()).isEqualTo(2);
        assertThat(top.lexicalRank()).isEqualTo(1);

        double expectedRrf = (1.0 / (60 + 2)) + (1.0 / (60 + 1));
        assertThat(top.rrfScore()).isCloseTo(expectedRrf, Offset.offset(1e-9));
        assertThat(top.finalScore()).isCloseTo(expectedRrf, Offset.offset(1e-9));
    }

    @Test
    void reusesSingleQueryEmbeddingAcrossRouterAndRetrievalWithoutDoubleEmbedding() {
        Mockito.clearInvocations(embeddingService);

        String query = "How does Article 4.2 balance indicator rounding work?";
        RoutingResult routing = intentRouter.route(query);
        RetrievalResult retrieval = retrievalService.retrieve(query, routing);

        assertThat(retrieval.chunks()).isNotEmpty();
        verify(embeddingService, times(1)).embedQuery(query);
        verify(embeddingService, times(1)).embed(query, EmbeddingInputType.QUERY);
        verify(embeddingService, never()).embedPassage(anyString());
        verify(embeddingService, never()).embedAll(anyList(), any());
    }
}
