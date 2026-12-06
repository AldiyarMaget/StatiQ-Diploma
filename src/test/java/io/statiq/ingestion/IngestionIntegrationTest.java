package io.statiq.ingestion;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "statiq.ingestion.on-startup=true",
        "statiq.ingestion.documents-path=./documents"
})
@AutoConfigureMockMvc
@Testcontainers
class IngestionIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>(
            DockerImageName.parse("pgvector/pgvector:pg16").asCompatibleSubstituteFor("postgres")
    )
            .withDatabaseName("statiq_ingestion_test")
            .withUsername("statiq")
            .withPassword("statiq");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private IngestionService ingestionService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private MockMvc mockMvc;

    @Test
    void ingestsSyntheticCorpusOnStartupIsIdempotentAndUpdatesApiStatus() throws Exception {
        Integer initialSegmentCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings",
                Integer.class
        );
        Integer initialDocCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(DISTINCT source_file) FROM statiq_embeddings",
                Integer.class
        );

        assertThat(initialDocCount).isEqualTo(4);
        assertThat(initialSegmentCount).isGreaterThanOrEqualTo(18);

        List<String> indexedSources = jdbcTemplate.queryForList(
                "SELECT DISTINCT source_file FROM statiq_embeddings ORDER BY source_file",
                String.class
        );
        assertThat(indexedSources).containsExactlyInAnyOrder(
                "ROLES.md",
                "core-regulations.md",
                "enterprise-api-spec.json",
                "reporting-gateway-api.yaml"
        );

        List<Map<String, Object>> docTypeCounts = jdbcTemplate.queryForList(
                "SELECT doc_type, COUNT(*) AS cnt FROM statiq_embeddings GROUP BY doc_type"
        );
        assertThat(docTypeCounts)
                .anySatisfy(row -> {
                    assertThat(row.get("doc_type")).isEqualTo(SwaggerSplitter.DOC_TYPE_OPENAPI);
                    assertThat(((Number) row.get("cnt")).intValue()).isEqualTo(11);
                })
                .anySatisfy(row -> {
                    assertThat(row.get("doc_type")).isEqualTo(DocumentIndexer.DOC_TYPE_REGULATION);
                    assertThat(((Number) row.get("cnt")).intValue()).isGreaterThanOrEqualTo(6);
                })
                .anySatisfy(row -> {
                    assertThat(row.get("doc_type")).isEqualTo(DocumentIndexer.DOC_TYPE_RBAC);
                    assertThat(((Number) row.get("cnt")).intValue()).isGreaterThanOrEqualTo(1);
                });

        // Verify 384D embeddings and generated tsvector columns are populated for every chunk
        Integer invalidVectors = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings WHERE embedding IS NULL OR vector_dims(embedding) <> 384",
                Integer.class
        );
        Integer nullTsv = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings WHERE tsv IS NULL",
                Integer.class
        );
        assertThat(invalidVectors).isZero();
        assertThat(nullTsv).isZero();

        Integer tsv104Matches = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings WHERE tsv @@ to_tsquery('simple', '104')",
                Integer.class
        );
        Integer tsvSubmitMatches = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings WHERE tsv @@ to_tsquery('simple', 'submit')",
                Integer.class
        );
        Integer tsvRoleMatches = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings WHERE tsv @@ to_tsquery('simple', 'operational_user')",
                Integer.class
        );
        assertThat(tsv104Matches).isGreaterThan(0);
        assertThat(tsvSubmitMatches).isGreaterThan(0);
        assertThat(tsvRoleMatches).isGreaterThan(0);

        // Verify metadata JSONB captures cyclic reference termination on CategoryNode endpoint
        String cyclicRefsJson = jdbcTemplate.queryForObject(
                "SELECT metadata->>'cyclicRefsTerminated' FROM statiq_embeddings "
                        + "WHERE section_path = '/api/v1/catalog/categories/tree [GET]'",
                String.class
        );
        assertThat(cyclicRefsJson).contains("#/components/schemas/CategoryNode");

        // Verify idempotency: re-running ingestion must replace by source_file with zero duplicates
        IngestionService.IngestionSummary reindexSummary = ingestionService.ingestConfiguredDirectory();
        assertThat(reindexSummary.documentsLoaded()).isEqualTo(4);
        assertThat(reindexSummary.segmentsIndexed()).isEqualTo(initialSegmentCount);

        Integer countAfterReindex = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM statiq_embeddings",
                Integer.class
        );
        assertThat(countAfterReindex).isEqualTo(initialSegmentCount);

        mockMvc.perform(get("/api/status"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ready"))
                .andExpect(jsonPath("$.database").value("UP"))
                .andExpect(jsonPath("$.pgvectorEnabled").value(true))
                .andExpect(jsonPath("$.documentsLoaded").value(4))
                .andExpect(jsonPath("$.segmentsIndexed").value(initialSegmentCount));
    }
}
