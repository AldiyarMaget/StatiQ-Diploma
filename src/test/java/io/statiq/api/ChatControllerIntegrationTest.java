package io.statiq.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.statiq.llm.ChatMessageTurn;
import io.statiq.llm.FallbackLlmClient;
import io.statiq.llm.LlmProviderException;
import io.statiq.llm.PrimaryLlmClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.net.SocketTimeoutException;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "statiq.ingestion.on-startup=true",
        "statiq.ingestion.documents-path=./documents"
})
@AutoConfigureMockMvc
@Testcontainers
class ChatControllerIntegrationTest {

    private static final Pattern MERMAID_BLOCK_PATTERN = Pattern.compile("(?is)```mermaid\\b.*?```");

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>(
            DockerImageName.parse("pgvector/pgvector:pg16").asCompatibleSubstituteFor("postgres")
    )
            .withDatabaseName("statiq_chat_test")
            .withUsername("statiq")
            .withPassword("statiq");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @MockBean
    private PrimaryLlmClient primaryLlmClient;

    @MockBean
    private FallbackLlmClient fallbackLlmClient;

    @BeforeEach
    void resetMocks() {
        when(primaryLlmClient.isAvailable()).thenReturn(true);
        when(fallbackLlmClient.isAvailable()).thenReturn(true);
    }

    @Test
    void userModeStripsJsonObjectsOutsideMermaidWhilePreservingMermaidAndCitations() throws Exception {
        String llmOutputWithLeakedJson = """
                Follow these steps to resolve Error 104 from Draft 010:
                1. Inspect validation findings.
                2. Correct indicator values under Article 4.2.

                ```json
                {
                  "organizationId": "550e8400-e29b-41d4-a716-446655440000",
                  "status": 104
                }
                ```

                {"leakedInline": true, "code": 104}

                ```mermaid
                graph TD
                    A[Draft 010] --> B{Validation?}
                    B -->|Pass| C[Approved 020]
                    B -->|Fail 104| D[Error 104: Resubmit]
                ```

                📎 Source: [core-regulations.md]
                """;

        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenReturn(llmOutputWithLeakedJson);

        String requestBody = """
                {
                  "question": "How do I resolve Error 104 from Draft 010?",
                  "mode": "user",
                  "history": []
                }
                """;

        MvcResult result = mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.intent").value("PROCESS_GUIDELINE"))
                .andExpect(jsonPath("$.sources").isArray())
                .andExpect(jsonPath("$.latencyMs").isNumber())
                .andReturn();

        JsonNode json = objectMapper.readTree(result.getResponse().getContentAsString());
        String answer = json.get("answer").asText();

        assertThat(answer).contains("```mermaid");
        assertThat(answer).contains("B{Validation?}");
        assertThat(answer).contains("📎 Source: [core-regulations.md]");
        assertThat(answer).doesNotContain("```json");
        assertThat(answer).doesNotContain("leakedInline");
        assertThat(answer).doesNotContain("organizationId");

        // Verify zero raw JSON objects exist anywhere outside ```mermaid blocks
        String proseOutsideMermaid = MERMAID_BLOCK_PATTERN.matcher(answer).replaceAll("");
        assertThat(proseOutsideMermaid).doesNotContain("{");
        assertThat(proseOutsideMermaid).doesNotContain("}");
    }

    @Test
    void analystModePreservesEndpointSignatureAndJsonSchema() throws Exception {
        String analystAnswer = """
                Endpoint: `POST /api/v1/packages/submit`

                ```json
                {
                  "organizationId": "string (UUID, required)",
                  "reportingPeriod": "integer (YYYYMM, required)"
                }
                ```

                📎 Source: [reporting-gateway-api.yaml]
                """;

        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenReturn(analystAnswer);

        String requestBody = """
                {
                  "question": "What endpoint submits the reporting package and what is its JSON request schema?",
                  "mode": "analyst",
                  "messages": []
                }
                """;

        MvcResult result = mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.intent").value("API_REQUEST"))
                .andExpect(jsonPath("$.sources[0]").value("reporting-gateway-api.yaml"))
                .andReturn();

        JsonNode json = objectMapper.readTree(result.getResponse().getContentAsString());
        String answer = json.get("answer").asText();
        assertThat(answer).contains("POST /api/v1/packages/submit");
        assertThat(answer).contains("```json");
        assertThat(answer).contains("\"organizationId\"");
    }

    @Test
    void normalizesInsufficientContextRefusalWithEmptySources() throws Exception {
        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenReturn("No relevant data found. [INSUFFICIENT_CONTEXT] Cannot answer.");

        String requestBody = """
                {
                  "question": "What is the recipe for espresso?",
                  "mode": "user"
                }
                """;

        mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.answer").value("[INSUFFICIENT_CONTEXT]"))
                .andExpect(jsonPath("$.sources").isEmpty());
    }

    @Test
    @SuppressWarnings("unchecked")
    void supportsBothMessagesAndHistoryKeysAndCapsToLastTenTurns() throws Exception {
        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenReturn("Guidance response.\n\n📎 Source: [core-regulations.md]");

        List<ChatHistoryMessage> twelveTurns = new ArrayList<>();
        for (int i = 1; i <= 12; i++) {
            String role = (i % 2 == 1) ? "user" : "assistant";
            twelveTurns.add(new ChatHistoryMessage(role, "Turn " + i));
        }

        ChatRequest messagesReq = new ChatRequest(
                "How do I fix Error 104?",
                "user",
                twelveTurns,
                null
        );

        mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(messagesReq)))
                .andExpect(status().isOk());

        ArgumentCaptor<List<ChatMessageTurn>> captor = ArgumentCaptor.forClass(List.class);
        verify(primaryLlmClient, times(1)).generate(anyString(), anyString(), captor.capture());

        List<ChatMessageTurn> passedHistory = captor.getValue();
        assertThat(passedHistory).hasSize(10);
        assertThat(passedHistory.get(0).content()).isEqualTo("Turn 3");
        assertThat(passedHistory.get(9).content()).isEqualTo("Turn 12");

        // Also verify 'history' key works interchangeably when 'messages' is omitted
        String historyJson = """
                {
                  "question": "Which roles can submit packages?",
                  "mode": "user",
                  "history": [
                    { "role": "user", "content": "Checking RBAC roles" },
                    { "role": "assistant", "content": "Sure, which role?" }
                  ]
                }
                """;

        mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(historyJson))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.intent").value("ROLES_AND_ACCESS"));

        verify(primaryLlmClient, times(2)).generate(anyString(), anyString(), captor.capture());
        assertThat(captor.getValue()).hasSize(2);
        assertThat(captor.getValue().get(0).content()).isEqualTo("Checking RBAC roles");
    }

    @Test
    void retriesWithExponentialBackoffAndFailsOverToFallbackOn429Or503OrTimeout() throws Exception {
        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenThrow(new LlmProviderException("HTTP 429 Too Many Requests", true, 429))
                .thenThrow(new LlmProviderException("HTTP 503 Service Unavailable", true, 503))
                .thenThrow(new LlmProviderException("Request timed out", true, null, new SocketTimeoutException("read timed out")));

        when(fallbackLlmClient.generate(anyString(), anyString(), anyList()))
                .thenReturn("Fallback response for Error 104.\n\n📎 Source: [core-regulations.md]");

        String requestBody = """
                {
                  "question": "How do I remediate Error 104?",
                  "mode": "user"
                }
                """;

        mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.answer").value("Fallback response for Error 104.\n\n📎 Source: [core-regulations.md]"))
                .andExpect(jsonPath("$.intent").value("PROCESS_GUIDELINE"));

        verify(primaryLlmClient, times(3)).generate(anyString(), anyString(), anyList());
        verify(fallbackLlmClient, times(1)).generate(anyString(), anyString(), anyList());
    }

    @Test
    void recoversOnRetryWithoutCallingFallbackAndReturns503WhenBothFail() throws Exception {
        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenThrow(new LlmProviderException("HTTP 429", true, 429))
                .thenReturn("Recovered on retry.\n\n📎 Source: [core-regulations.md]");

        String requestBody = """
                {
                  "question": "How does Draft 010 work?",
                  "mode": "user"
                }
                """;

        mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.answer").value("Recovered on retry.\n\n📎 Source: [core-regulations.md]"));

        verify(primaryLlmClient, times(2)).generate(anyString(), anyString(), anyList());
        verify(fallbackLlmClient, never()).generate(anyString(), anyString(), anyList());

        // Now simulate both providers failing -> HTTP 503 with ChatErrorResponse
        when(primaryLlmClient.generate(anyString(), anyString(), anyList()))
                .thenThrow(new LlmProviderException("HTTP 503", true, 503));
        when(fallbackLlmClient.generate(anyString(), anyString(), anyList()))
                .thenThrow(new LlmProviderException("Fallback unavailable", false, 503));

        mockMvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value(503))
                .andExpect(jsonPath("$.error").isNotEmpty());
    }
}
