package io.statiq;

import dev.langchain4j.model.embedding.EmbeddingModel;
import io.statiq.embedding.OnnxEmbeddingService;
import org.junit.jupiter.api.AfterEach;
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
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class SystemIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>(
            DockerImageName.parse("pgvector/pgvector:pg16").asCompatibleSubstituteFor("postgres")
    )
            .withDatabaseName("statiq_test")
            .withUsername("statiq")
            .withPassword("statiq");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private OnnxEmbeddingService embeddingService;

    @Autowired
    private EmbeddingModel embeddingModel;

    @AfterEach
    void cleanEmbeddingsTable() {
        jdbcTemplate.execute("DELETE FROM statiq_embeddings");
    }

    @Test
    void flywayMigrationCreatesExtensionTableAndIndexes() {
        Boolean vectorExtensionExists = jdbcTemplate.queryForObject(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')",
                Boolean.class
        );
        assertThat(vectorExtensionExists).isTrue();

        List<String> columns = jdbcTemplate.queryForList(
                "SELECT column_name FROM information_schema.columns "
                        + "WHERE table_schema = 'public' AND table_name = 'statiq_embeddings'",
                String.class
        );
        assertThat(columns).containsExactlyInAnyOrder(
                "id",
                "source_file",
                "doc_type",
                "section_path",
                "content",
                "metadata",
                "embedding",
                "tsv",
                "created_at"
        );

        List<Map<String, Object>> indexes = jdbcTemplate.queryForList(
                "SELECT indexname, indexdef FROM pg_indexes "
                        + "WHERE schemaname = 'public' AND tablename = 'statiq_embeddings'"
        );
        assertThat(indexes)
                .anySatisfy(idx -> {
                    assertThat(idx.get("indexname")).isEqualTo("idx_statiq_embeddings_embedding_hnsw");
                    assertThat(String.valueOf(idx.get("indexdef"))).contains("USING hnsw");
                    assertThat(String.valueOf(idx.get("indexdef"))).contains("vector_cosine_ops");
                })
                .anySatisfy(idx -> {
                    assertThat(idx.get("indexname")).isEqualTo("idx_statiq_embeddings_tsv_gin");
                    assertThat(String.valueOf(idx.get("indexdef"))).contains("USING gin");
                    assertThat(String.valueOf(idx.get("indexdef"))).contains("tsv");
                });

        UUID rowId = UUID.randomUUID();
        float[] vector = embeddingService.embedPassage("Validation status 104 requires ledger correction.");
        jdbcTemplate.update(
                "INSERT INTO statiq_embeddings (id, source_file, doc_type, section_path, content, metadata, embedding) "
                        + "VALUES (?, ?, ?, ?, ?, ?::jsonb, ?::vector)",
                rowId,
                "core-regulations.md",
                "REGULATION_DOC",
                "Section 4.2",
                "Validation status 104 requires ledger correction.",
                "{\"section\":\"4.2\"}",
                toPgVectorLiteral(vector)
        );

        String generatedTsv = jdbcTemplate.queryForObject(
                "SELECT tsv::text FROM statiq_embeddings WHERE id = ?",
                String.class,
                rowId
        );
        assertThat(generatedTsv).contains("104").contains("validation");
    }

    @Test
    void healthEndpointReturnsUp() throws Exception {
        mockMvc.perform(get("/api/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.service").value("statiq-core"));
    }

    @Test
    void statusEndpointReturnsReadyWithZeroCountsOnEmptyDatabase() throws Exception {
        mockMvc.perform(get("/api/status"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ready"))
                .andExpect(jsonPath("$.database").value("UP"))
                .andExpect(jsonPath("$.pgvectorEnabled").value(true))
                .andExpect(jsonPath("$.embeddingModel").value("e5-small-v2-q"))
                .andExpect(jsonPath("$.embeddingDimension").value(384))
                .andExpect(jsonPath("$.documentsLoaded").value(0))
                .andExpect(jsonPath("$.segmentsIndexed").value(0));
    }

    @Test
    void statusEndpointReturnsDatabaseModelAndCounts() throws Exception {
        insertSampleSegment("core-regulations.md", "REGULATION_DOC", "Section 1", "General reporting rules.");
        insertSampleSegment("openapi-spec.json", "OPENAPI_OPERATION", "POST /api/v1/packages", "Submit package endpoint.");

        mockMvc.perform(get("/api/status"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ready"))
                .andExpect(jsonPath("$.database").value("UP"))
                .andExpect(jsonPath("$.pgvectorEnabled").value(true))
                .andExpect(jsonPath("$.embeddingModel").value("e5-small-v2-q"))
                .andExpect(jsonPath("$.embeddingDimension").value(384))
                .andExpect(jsonPath("$.documentsLoaded").value(2))
                .andExpect(jsonPath("$.segmentsIndexed").value(2));
    }

    @Test
    void injectedEmbeddingModelBeanDelegatesToPlatformThreadPool() throws Exception {
        assertThat(embeddingModel.dimension()).isEqualTo(384);
        try (ExecutorService virtualExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<float[]> future = virtualExecutor.submit(
                    () -> embeddingModel.embed("query: Test isolated bean").content().vector()
            );
            assertThat(future.get()).hasSize(384);
        }
    }

    private void insertSampleSegment(String sourceFile, String docType, String sectionPath, String content) {
        float[] vector = embeddingService.embedPassage(content);
        jdbcTemplate.update(
                "INSERT INTO statiq_embeddings (id, source_file, doc_type, section_path, content, embedding) "
                        + "VALUES (?, ?, ?, ?, ?, ?::vector)",
                UUID.randomUUID(),
                sourceFile,
                docType,
                sectionPath,
                content,
                toPgVectorLiteral(vector)
        );
    }

    private static String toPgVectorLiteral(float[] vector) {
        StringBuilder sb = new StringBuilder(vector.length * 10);
        sb.append('[');
        for (int i = 0; i < vector.length; i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(vector[i]);
        }
        sb.append(']');
        return sb.toString();
    }
}
