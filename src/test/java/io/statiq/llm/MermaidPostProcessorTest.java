package io.statiq.llm;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class MermaidPostProcessorTest {

    private final MermaidPostProcessor processor = new MermaidPostProcessor();

    @Test
    void normalizesGluedSyntaxEntitiesQuotesAndPreservesValidDiagram() {
        String raw = """
                Workflow summary:
                ```Mermaid
                graph TD A[Draft 010]B{Validation?}
                B -->|Valid| C["Approved &lt;b&gt;020&lt;/b&gt;
                Archived"]
                B -->|Invalid → Retry| D["Error 104]
                ```
                """.replace("\n", "\r\n");

        String sanitized = processor.sanitize(raw);

        assertThat(sanitized).contains("```mermaid\ngraph TD\n");
        assertThat(sanitized).contains("A[Draft 010]\n    B{Validation?}");
        assertThat(sanitized).contains("-->|Invalid --> Retry|");
        assertThat(sanitized).contains("&lt;br/&gt;");
        assertThat(sanitized).contains("D[\"Error 104\"]");
        assertThat(sanitized).doesNotContain("\r\n");
    }

    @Test
    void acceptsValidHeadersAndHealsBareGraphKeyword() {
        assertThat(processor.isValidHeader("graph TD")).isTrue();
        assertThat(processor.isValidHeader("flowchart LR")).isTrue();
        assertThat(processor.isValidHeader("stateDiagram-v2")).isTrue();
        assertThat(processor.isValidHeader("sequenceDiagram")).isTrue();
        assertThat(processor.isValidHeader("classDiagram")).isTrue();
        assertThat(processor.isValidHeader("erDiagram")).isTrue();
        assertThat(processor.isValidHeader("unknownChartType")).isFalse();

        String bareGraph = """
                ```mermaid
                graph
                    A[Start] --> B[End]
                ```
                """;
        String fixedBare = processor.sanitize(bareGraph);
        assertThat(fixedBare).contains("```mermaid\ngraph TD\n    A[Start] --> B[End]");
    }

    @Test
    void downgradesInvalidDiagramHeaderToTextFenceToPreventClientCrash() {
        String invalid = """
                Here is a chart:
                ```mermaid
                %% comment only
                notAValidMermaidHeader
                    A --> B
                ```
                """;

        String sanitized = processor.sanitize(invalid);

        assertThat(sanitized).doesNotContain("```mermaid");
        assertThat(sanitized).contains("```text\n%% comment only\nnotAValidMermaidHeader");
    }

    @Test
    void closesUnclosedTrailingMermaidFence() {
        String unclosed = """
                ```mermaid
                stateDiagram-v2
                    [*] --> Draft_010
                    Draft_010 --> Validation
                """;

        String sanitized = processor.sanitize(unclosed);

        assertThat(sanitized).startsWith("```mermaid\nstateDiagram-v2");
        assertThat(sanitized).endsWith("```");
    }
}
