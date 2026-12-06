package io.statiq.ingestion;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.nio.file.Path;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class DocumentIndexerTest {

    private WordPieceTokenCounter tokenCounter;
    private DocumentIndexer indexer;

    @BeforeEach
    void setUp() {
        tokenCounter = new WordPieceTokenCounter();
        IngestionProperties properties = new IngestionProperties();
        indexer = new DocumentIndexer(tokenCounter, properties);
    }

    @AfterEach
    void tearDown() {
        tokenCounter.close();
    }

    @Test
    void nativeWordPieceTokenizerLoadsFromClasspathAndCountsTokensAccurately() {
        assertThat(tokenCounter.isUsingNativeTokenizer()).isTrue();
        assertThat(tokenCounter.countTokens("Draft 010 Validation Approved 020 Error 104")).isGreaterThan(5);
    }

    @Test
    void splitsMarkdownByHeadersAndAssignsDocTypesAndBreadcrumbs() throws Exception {
        List<IngestedChunk> regulationChunks = indexer.indexMarkdown(
                Path.of("documents/core-regulations.md"),
                "core-regulations.md"
        );
        List<IngestedChunk> rbacChunks = indexer.indexMarkdown(
                Path.of("documents/ROLES.md"),
                "ROLES.md"
        );

        assertThat(regulationChunks).isNotEmpty();
        assertThat(regulationChunks)
                .allSatisfy(chunk -> {
                    assertThat(chunk.docType()).isEqualTo(DocumentIndexer.DOC_TYPE_REGULATION);
                    assertThat(tokenCounter.countTokens(chunk.content())).isLessThanOrEqualTo(450);
                });

        assertThat(regulationChunks)
                .extracting(IngestedChunk::sectionPath)
                .contains(
                        "Core Regulations",
                        "Core Regulations > Package Lifecycle",
                        "Core Regulations > Package Lifecycle > Lifecycle States and Transitions",
                        "Core Regulations > Package Lifecycle > Error 104 Handling",
                        "Core Regulations > Annual Reporting & Verification Cycles > Article 4.2 Balance Indicator Rules",
                        "Core Regulations > Annual Reporting & Verification Cycles > Comprehensive Ledger Validation and Reconciliation Protocol"
                );

        long protocolChunks = regulationChunks.stream()
                .filter(c -> c.sectionPath().endsWith("Comprehensive Ledger Validation and Reconciliation Protocol"))
                .count();
        assertThat(protocolChunks).isGreaterThanOrEqualTo(2);

        assertThat(rbacChunks).isNotEmpty();
        assertThat(rbacChunks)
                .allSatisfy(chunk -> {
                    assertThat(chunk.docType()).isEqualTo(DocumentIndexer.DOC_TYPE_RBAC);
                    assertThat(tokenCounter.countTokens(chunk.content())).isLessThanOrEqualTo(450);
                });
    }

    @Test
    void enforcesMax450WordPieceTokenCeilingAndPreservesBreadcrumbsOnVeryLongSection() {
        StringBuilder longBody = new StringBuilder();
        for (int i = 1; i <= 140; i++) {
            longBody.append("Clause ").append(i)
                    .append(": Reporting organizations must reconcile balance indicator BAL_101 ")
                    .append("with audited trial ledger totals and verify status 104 remediation rules. ");
            if (i % 15 == 0) {
                longBody.append("\n\n");
            }
        }

        String markdown = """
                # Enterprise Operations Manual

                ## Code Examples
                ```bash
                # This comment inside a fenced block must not create a section
                echo "status 104"
                ```

                ### Long Reconciliation Section
                """ + longBody;

        assertThat(tokenCounter.countTokens(longBody.toString())).isGreaterThan(2000);

        List<IngestedChunk> chunks = indexer.indexMarkdown(markdown, "manual.md");

        List<IngestedChunk> longSectionChunks = chunks.stream()
                .filter(c -> "Enterprise Operations Manual > Code Examples > Long Reconciliation Section"
                        .equals(c.sectionPath()))
                .toList();

        assertThat(longSectionChunks.size()).isGreaterThanOrEqualTo(5);
        assertThat(longSectionChunks)
                .allSatisfy(chunk -> {
                    assertThat(chunk.docType()).isEqualTo(DocumentIndexer.DOC_TYPE_REGULATION);
                    assertThat(chunk.metadata()).containsEntry("windowed", true);
                    assertThat(tokenCounter.countTokens(chunk.content())).isLessThanOrEqualTo(450);
                });

        // Verify fenced code block comment did not create a spurious breadcrumb
        assertThat(chunks)
                .extracting(IngestedChunk::sectionPath)
                .noneMatch(path -> path.contains("This comment inside a fenced block"));
    }

    @Test
    void usesHeuristicFallbackWhenTokenizerResourceIsMissing() {
        try (WordPieceTokenCounter fallbackCounter = new WordPieceTokenCounter("/missing-tokenizer.json")) {
            assertThat(fallbackCounter.isUsingNativeTokenizer()).isFalse();
            assertThat(fallbackCounter.countTokens("Validate Error 104 package status")).isGreaterThan(0);
        }
    }
}
