package io.statiq.llm;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.statiq.retrieval.RetrievedChunk;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/**
 * Constructs role-adaptive, strictly grounded prompts for {@code user} and {@code analyst}
 * personas and enforces deterministic refusal, persona hygiene, and source provenance (FR-05, FR-06, FR-07).
 */
@Component
public class PromptBuilder {

    public static final String INSUFFICIENT_CONTEXT_MARKER = "[INSUFFICIENT_CONTEXT]";
    public static final String MODE_USER = "user";
    public static final String MODE_ANALYST = "analyst";

    private static final Pattern MERMAID_FENCE_PATTERN = Pattern.compile("(?is)```mermaid\\b.*?```");
    private static final Pattern JSON_FENCE_PATTERN = Pattern.compile("(?is)```json\\b[\\s\\S]*?```");
    private static final Pattern JSON_KEY_VALUE_HINT = Pattern.compile("\"[^\"]+\"\\s*:");

    private static final String USER_MODE_RULES = """
            ACTIVE PERSONA: OPERATIONAL USER (`user` mode)
            - Write in clear, accessible operational language with numbered procedural steps.
            - Explain lifecycle states, business rules, roles, and remediation actions clearly.
            - STRICT NEGATIVE CONSTRAINTS:
              1. NEVER include raw JSON objects, JSON schemas, or ```json code blocks.
              2. NEVER include HTTP headers (e.g., Content-Type, Authorization, X-Idempotency-Key) or cURL commands.
              3. When describing a multi-step lifecycle or workflow, include a clean ```mermaid diagram (`stateDiagram-v2`, `flowchart TD`, `graph TD`, or `sequenceDiagram`) using Latin node IDs.
            """;

    private static final String ANALYST_MODE_RULES = """
            ACTIVE PERSONA: TECHNICAL INTEGRATION ANALYST (`analyst` mode)
            - Provide exact technical integration details derived from the retrieved context.
            - Include HTTP methods, exact endpoint paths, path/query/header parameters (with types and required flags),
              structured ```json request/response schema examples, and HTTP/internal status codes.
            - You may include a ```mermaid `sequenceDiagram` or `flowchart TD` when helpful.
            """;

    private final ObjectMapper objectMapper;

    public PromptBuilder(ObjectMapper objectMapper) {
        this.objectMapper = Objects.requireNonNull(objectMapper, "objectMapper must not be null");
    }

    public String normalizeMode(String mode) {
        return MODE_ANALYST.equalsIgnoreCase(mode != null ? mode.trim() : "")
                ? MODE_ANALYST
                : MODE_USER;
    }

    public String buildSystemPrompt(String mode) {
        String normalizedMode = normalizeMode(mode);
        String personaRules = MODE_ANALYST.equals(normalizedMode) ? ANALYST_MODE_RULES : USER_MODE_RULES;

        return """
                You are StatIQ, an enterprise knowledge discovery assistant for corporate regulations, RBAC access matrices, and OpenAPI 3.0 specifications.

                STRICT GROUNDING & REFUSAL RULES:
                1. Answer ONLY using facts explicitly present in the RETRIEVED CONTEXT below.
                2. NEVER rely on external world knowledge and NEVER invent endpoint paths, JSON fields, role codes, or error codes.
                3. If the retrieved context is empty or does not contain sufficient factual evidence to answer the user's question, respond with EXACTLY:
                   [INSUFFICIENT_CONTEXT]
                   and nothing else.
                4. Answer in the same language as the user's question.
                5. For every grounded answer (not [INSUFFICIENT_CONTEXT]), cite exact document filenames at the end in the format:
                   📎 Source: [filename]

                %s
                MERMAID DIAGRAM RULES (when generating diagrams):
                - Put each node and transition on its own line.
                - Use Latin-only node identifiers (e.g., Draft_010, Validation, Step1).
                - Close every subgraph with `end`.
                - Keep explanatory prose outside the ```mermaid block.
                """.formatted(personaRules);
    }

    public String buildUserPrompt(String question, List<RetrievedChunk> chunks, String mode) {
        String normalizedMode = normalizeMode(mode);
        if (chunks == null || chunks.isEmpty()) {
            return """
                    RETRIEVED CONTEXT:
                    (No relevant documents were retrieved.)

                    QUESTION: %s

                    Since no supporting evidence was retrieved, respond strictly with: %s
                    """.formatted(question, INSUFFICIENT_CONTEXT_MARKER);
        }

        StringBuilder contextBuilder = new StringBuilder();
        for (int i = 0; i < chunks.size(); i++) {
            RetrievedChunk chunk = chunks.get(i);
            if (i > 0) {
                contextBuilder.append("\n\n---\n\n");
            }
            contextBuilder.append("[Source: ").append(chunk.sourceFile())
                    .append(" | Section: ").append(chunk.sectionPath() != null ? chunk.sectionPath() : "Root")
                    .append(" | Type: ").append(chunk.docType())
                    .append("]\n")
                    .append(chunk.content());
        }

        return """
                RETRIEVED CONTEXT:
                %s

                MODE: %s
                QUESTION: %s

                Respond strictly from RETRIEVED CONTEXT above. If evidence is missing, output only %s.
                Otherwise conclude with `📎 Source: [filename]`.
                """.formatted(contextBuilder.toString(), normalizedMode, question, INSUFFICIENT_CONTEXT_MARKER);
    }

    /**
     * Enforces deterministic refusal normalization, removes any leaked JSON blocks/objects in
     * {@code user} mode outside {@code ```mermaid} blocks, and appends provenance citations when
     * missing on grounded responses.
     */
    public String enforcePersonaAndCitations(String answer, String mode, List<String> sources) {
        if (answer == null || answer.isBlank() || answer.contains(INSUFFICIENT_CONTEXT_MARKER)) {
            return INSUFFICIENT_CONTEXT_MARKER;
        }

        String processed = answer.trim();
        if (MODE_USER.equals(normalizeMode(mode))) {
            processed = stripJsonOutsideMermaid(processed);
        }

        if (processed.isBlank() || processed.contains(INSUFFICIENT_CONTEXT_MARKER)) {
            return INSUFFICIENT_CONTEXT_MARKER;
        }

        if (sources != null && !sources.isEmpty() && !hasSourceCitation(processed)) {
            String formattedSources = sources.stream()
                    .filter(s -> s != null && !s.isBlank())
                    .distinct()
                    .map(s -> "[" + s + "]")
                    .collect(Collectors.joining(", "));
            if (!formattedSources.isEmpty()) {
                processed = processed + "\n\n📎 Source: " + formattedSources;
            }
        }

        return processed;
    }

    String stripJsonOutsideMermaid(String text) {
        StringBuilder output = new StringBuilder(text.length());
        Matcher mermaidMatcher = MERMAID_FENCE_PATTERN.matcher(text);
        int cursor = 0;

        while (mermaidMatcher.find()) {
            String nonMermaidSegment = text.substring(cursor, mermaidMatcher.start());
            output.append(stripJsonFromProse(nonMermaidSegment));
            output.append(mermaidMatcher.group());
            cursor = mermaidMatcher.end();
        }

        if (cursor < text.length()) {
            output.append(stripJsonFromProse(text.substring(cursor)));
        }

        return output.toString()
                .replaceAll("\\n{3,}", "\n\n")
                .trim();
    }

    private String stripJsonFromProse(String prose) {
        if (prose == null || prose.isEmpty()) {
            return "";
        }
        String withoutJsonFences = JSON_FENCE_PATTERN.matcher(prose).replaceAll("");
        return removeStandaloneJsonObjects(withoutJsonFences);
    }

    private String removeStandaloneJsonObjects(String input) {
        StringBuilder sb = new StringBuilder(input.length());
        int i = 0;
        while (i < input.length()) {
            char c = input.charAt(i);
            if (c == '{') {
                int end = findBalancedBraceEnd(input, i);
                if (end != -1) {
                    String candidate = input.substring(i, end + 1);
                    if (isJsonObjectCandidate(candidate)) {
                        i = end + 1;
                        continue;
                    }
                }
            }
            sb.append(c);
            i++;
        }
        return sb.toString();
    }

    private boolean isJsonObjectCandidate(String candidate) {
        if (!JSON_KEY_VALUE_HINT.matcher(candidate).find()) {
            return false;
        }
        try {
            JsonNode node = objectMapper.readTree(candidate);
            return node != null && node.isObject();
        } catch (Exception ex) {
            return candidate.contains("\n") && candidate.contains(":");
        }
    }

    private static int findBalancedBraceEnd(String text, int startIndex) {
        int depth = 0;
        boolean inString = false;
        boolean escaped = false;

        for (int i = startIndex; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (escaped) {
                escaped = false;
                continue;
            }
            if (ch == '\\' && inString) {
                escaped = true;
                continue;
            }
            if (ch == '"') {
                inString = !inString;
                continue;
            }
            if (!inString) {
                if (ch == '{') {
                    depth++;
                } else if (ch == '}') {
                    depth--;
                    if (depth == 0) {
                        return i;
                    }
                }
            }
        }
        return -1;
    }

    private static boolean hasSourceCitation(String text) {
        String lower = text.toLowerCase(Locale.ROOT);
        return lower.contains("📎 source:") || lower.contains("📎 источник:");
    }
}
