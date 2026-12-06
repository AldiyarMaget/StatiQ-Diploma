package io.statiq.ingestion;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.nio.file.Path;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class SwaggerSplitterTest {

    private SwaggerSplitter splitter;

    @BeforeEach
    void setUp() {
        splitter = new SwaggerSplitter(new ObjectMapper(), 10);
    }

    @Test
    void splitsYamlAndJsonCorpusSpecsIntoAtomicOperationsWithMetadata() throws Exception {
        Path yamlPath = Path.of("documents/reporting-gateway-api.yaml");
        Path jsonPath = Path.of("documents/enterprise-api-spec.json");

        assertThat(splitter.isOpenApiFile(yamlPath)).isTrue();
        assertThat(splitter.isOpenApiFile(jsonPath)).isTrue();

        List<IngestedChunk> yamlChunks = splitter.split(yamlPath, "reporting-gateway-api.yaml");
        List<IngestedChunk> jsonChunks = splitter.split(jsonPath, "enterprise-api-spec.json");

        assertThat(yamlChunks).hasSize(7);
        assertThat(jsonChunks).hasSize(4);

        IngestedChunk submitOp = yamlChunks.stream()
                .filter(c -> "/api/v1/packages/submit [POST]".equals(c.sectionPath()))
                .findFirst()
                .orElseThrow();

        assertThat(submitOp.docType()).isEqualTo(SwaggerSplitter.DOC_TYPE_OPENAPI);
        assertThat(submitOp.metadata())
                .containsEntry("httpMethod", "POST")
                .containsEntry("path", "/api/v1/packages/submit")
                .containsEntry("operationId", "submitReportingPackage");
        assertThat(submitOp.metadata().get("tags")).asList().containsExactly("Packages", "Submission");
        assertThat(submitOp.content())
                .contains("POST /api/v1/packages/submit")
                .contains("X-Idempotency-Key")
                .contains("ANNUAL_BALANCE")
                .contains("lifecycle code 104");

        IngestedChunk auditExportOp = jsonChunks.stream()
                .filter(c -> "/api/v1/audit/exports [POST]".equals(c.sectionPath()))
                .findFirst()
                .orElseThrow();

        assertThat(auditExportOp.metadata())
                .containsEntry("httpMethod", "POST")
                .containsEntry("operationId", "createAuditExportJob");
        assertThat(auditExportOp.content())
                .contains("400 Bad Request")
                .contains("401 Unauthorized")
                .contains("422 Unprocessable Entity")
                .contains("\"violations\"")
                .contains("\"reason\"");
    }

    @Test
    void expandsSevenLevelLinearDtoChainAndDuplicatesSharedSiblingSchemasWithoutTruncation() throws Exception {
        Path yamlPath = Path.of("documents/reporting-gateway-api.yaml");
        List<IngestedChunk> chunks = splitter.split(yamlPath, "reporting-gateway-api.yaml");

        IngestedChunk envelopeOp = chunks.stream()
                .filter(c -> "/api/v1/submissions/{submissionId}/envelope [GET]".equals(c.sectionPath()))
                .findFirst()
                .orElseThrow();

        String content = envelopeOp.content();
        // Verify full 7-level linear chain: SubmissionEnvelope -> OrganizationProfile -> LegalEntity
        // -> RegistrationDetails -> AddressInfo -> GeoLocation -> Coordinates
        assertThat(content)
                .contains("profileCode")
                .contains("registeredName")
                .contains("registryNumber")
                .contains("streetLine")
                .contains("regionCode")
                .contains("latitude")
                .contains("longitude")
                .contains("WGS84")
                .doesNotContain("$ref_truncated")
                .doesNotContain("$ref_cycle");

        // Verify ContactInfo is expanded in FULL for both billingContact and technicalContact (backtracking)
        int billingIdx = content.indexOf("\"billingContact\" :");
        int technicalIdx = content.indexOf("\"technicalContact\" :");
        assertThat(billingIdx).isGreaterThan(0);
        assertThat(technicalIdx).isGreaterThan(billingIdx);

        String billingSlice = content.substring(billingIdx, technicalIdx);
        String technicalSlice = content.substring(technicalIdx);
        assertThat(billingSlice).contains("\"fullName\"").contains("\"phoneExtension\"");
        assertThat(technicalSlice).contains("\"fullName\"").contains("\"phoneExtension\"");
    }

    @Test
    void terminatesCyclicSchemaRefsDeterministicallyWithoutStackOverflow() throws Exception {
        Path yamlPath = Path.of("documents/reporting-gateway-api.yaml");
        List<IngestedChunk> chunks = splitter.split(yamlPath, "reporting-gateway-api.yaml");

        IngestedChunk categoryOp = chunks.stream()
                .filter(c -> "/api/v1/catalog/categories/tree [GET]".equals(c.sectionPath()))
                .findFirst()
                .orElseThrow();

        assertThat(categoryOp.content())
                .contains("\"$ref_cycle\"")
                .contains("#/components/schemas/CategoryNode");

        assertThat(categoryOp.metadata().get("cyclicRefsTerminated"))
                .asList()
                .containsExactly("#/components/schemas/CategoryNode");
    }

    @Test
    void resolvesRefsInsideAllOfOneOfAnyOfParametersAndCapsDepthAtTen() throws Exception {
        String spec = """
                {
                  "openapi": "3.0.3",
                  "info": {"title": "Depth & Composition Test", "version": "1.0.0"},
                  "paths": {
                    "/api/v1/deep/{id}": {
                      "parameters": [
                        {"$ref": "#/components/parameters/SharedIdParam"}
                      ],
                      "post": {
                        "operationId": "deepCompositeOp",
                        "requestBody": {
                          "content": {
                            "application/json": {
                              "schema": {
                                "allOf": [
                                  {"$ref": "#/components/schemas/Level1"},
                                  {
                                    "oneOf": [
                                      {"$ref": "#/components/schemas/VariantA"},
                                      {"$ref": "#/components/schemas/VariantB"}
                                    ]
                                  },
                                  {
                                    "anyOf": [
                                      {"$ref": "#/components/schemas/VariantA"}
                                    ]
                                  }
                                ]
                              }
                            }
                          }
                        },
                        "responses": {
                          "200": {"$ref": "#/components/responses/OkResponse"}
                        }
                      }
                    }
                  },
                  "components": {
                    "parameters": {
                      "SharedIdParam": {"name": "id", "in": "path", "required": true, "schema": {"type": "string"}}
                    },
                    "responses": {
                      "OkResponse": {"description": "Successful response"}
                    },
                    "schemas": {
                      "VariantA": {"type": "object", "properties": {"alpha": {"type": "string"}}},
                      "VariantB": {"type": "object", "properties": {"beta": {"type": "integer"}}},
                      "Level1": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level2"}}},
                      "Level2": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level3"}}},
                      "Level3": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level4"}}},
                      "Level4": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level5"}}},
                      "Level5": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level6"}}},
                      "Level6": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level7"}}},
                      "Level7": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level8"}}},
                      "Level8": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level9"}}},
                      "Level9": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level10"}}},
                      "Level10": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Level11"}, "marker10": {"type": "string"}}},
                      "Level11": {"type": "object", "properties": {"marker11": {"type": "string"}}}
                    }
                  }
                }
                """;

        List<IngestedChunk> chunks = splitter.split(spec, "deep-test.json");
        assertThat(chunks).hasSize(1);
        String content = chunks.get(0).content();

        assertThat(content)
                .contains("\"id\"")
                .contains("Successful response")
                .contains("\"alpha\"")
                .contains("\"beta\"")
                .contains("\"marker10\"")
                .contains("\"$ref_truncated\"")
                .contains("#/components/schemas/Level11")
                .doesNotContain("\"marker11\"");
    }
}
