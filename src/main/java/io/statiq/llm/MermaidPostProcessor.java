package io.statiq.llm;

import org.springframework.stereotype.Component;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Normalizes fenced {@code ```mermaid} blocks emitted by LLMs, repairs common syntax glitches,
 * and validates diagram headers before delivery to the frontend renderer (FR-07).
 */
@Component
public class MermaidPostProcessor {

    private static final String MERMAID_MARKER = "```mermaid";
    private static final String TEXT_MARKER = "```text";
    private static final String END_MARKER = "```";

    private static final Pattern OPENING_FENCE_PATTERN = Pattern.compile("(?im)^[ \\t]*```\\s*mermaid\\b[ \\t]*");
    private static final Pattern GLUED_GRAPH_DIRECTION = Pattern.compile(
            "(?m)^([ \\t]*(?:graph|flowchart)\\s+(?:TD|TB|BT|RL|LR))\\s+(?=\\S)"
    );
    private static final Pattern BARE_GRAPH_HEADER = Pattern.compile(
            "(?m)^([ \\t]*(?:graph|flowchart))\\s*$"
    );
    private static final Pattern VALID_HEADER_PATTERN = Pattern.compile(
            "^(?:(?:graph|flowchart)\\s+(?:TD|TB|BT|RL|LR)|sequenceDiagram|stateDiagram(?:-v2)?|classDiagram|erDiagram)\\b.*$"
    );

    public String sanitize(String markdown) {
        if (markdown == null || markdown.isEmpty()) {
            return markdown == null ? "" : "";
        }

        String normalizedInput = markdown.replace("\r\n", "\n").replace('\r', '\n');
        StringBuilder result = new StringBuilder(normalizedInput.length());
        Matcher openingMatcher = OPENING_FENCE_PATTERN.matcher(normalizedInput);
        int cursor = 0;

        while (openingMatcher.find()) {
            if (openingMatcher.start() < cursor) {
                continue;
            }
            result.append(normalizedInput, cursor, openingMatcher.start());

            int codeStart = openingMatcher.end();
            if (codeStart < normalizedInput.length() && normalizedInput.charAt(codeStart) == '\n') {
                codeStart++;
            }

            int closingIndex = findClosingFence(normalizedInput, codeStart);
            String rawCode;
            if (closingIndex == -1) {
                rawCode = normalizedInput.substring(codeStart);
                cursor = normalizedInput.length();
            } else {
                rawCode = normalizedInput.substring(codeStart, closingIndex);
                cursor = closingIndex + END_MARKER.length();
                if (cursor < normalizedInput.length() && normalizedInput.charAt(cursor) == ' ') {
                    while (cursor < normalizedInput.length() && normalizedInput.charAt(cursor) == ' ') {
                        cursor++;
                    }
                }
            }

            String cleanedCode = cleanMermaidCode(rawCode);
            if (hasValidDiagramHeader(cleanedCode)) {
                result.append(MERMAID_MARKER).append('\n').append(cleanedCode).append(END_MARKER);
            } else {
                result.append(TEXT_MARKER).append('\n').append(cleanedCode).append(END_MARKER);
            }
        }

        if (cursor < normalizedInput.length()) {
            result.append(normalizedInput.substring(cursor));
        }
        return result.toString();
    }

    public String fix(String markdown) {
        return sanitize(markdown);
    }

    public boolean isValidHeader(String headerLine) {
        if (headerLine == null || headerLine.isBlank()) {
            return false;
        }
        return VALID_HEADER_PATTERN.matcher(headerLine.trim()).matches();
    }

    private boolean hasValidDiagramHeader(String cleanedCode) {
        for (String line : cleanedCode.split("\n")) {
            String trimmed = line.trim();
            if (trimmed.isEmpty() || trimmed.startsWith("%%")) {
                continue;
            }
            return isValidHeader(trimmed);
        }
        return false;
    }

    private String cleanMermaidCode(String code) {
        // 1. Decode HTML entities sometimes escaped by LLMs
        code = code.replace("&lt;", "<")
                .replace("&gt;", ">")
                .replace("&quot;", "\"")
                .replace("&#39;", "'")
                .replace("&amp;", "&");

        // 2. Replace smart quotes, Unicode arrows, and bare ampersands before inserting safe <br/> entities
        code = code.replace("«", "'")
                .replace("»", "'")
                .replace("→", "-->")
                .replace("&", " and ");

        // 3. Strip stray nested code fences and markdown bold headers inside diagram blocks
        code = code.replaceAll("(?i)```mermaid", "").replace("```", "");
        code = code.replaceAll("(?m)^\\s*\\*\\*[^\\n]*\\*\\*\\s*$", "");

        // 4. Normalize bare `graph`/`flowchart` without direction and split glued first node
        code = BARE_GRAPH_HEADER.matcher(code).replaceAll("$1 TD");
        code = GLUED_GRAPH_DIRECTION.matcher(code).replaceAll("$1\n    ");

        // 5. Split glued subgraph keywords and glued consecutive node declarations
        code = code.replace("endsubgraph", "end\nsubgraph")
                .replace("]subgraph", "]\nsubgraph")
                .replace("}subgraph", "}\nsubgraph");
        code = code.replaceAll("([\\]\\}])\\s*([A-Za-z])", "$1\n    $2");

        // 6. Replace literal newlines inside quoted node labels and escape inner HTML brackets
        code = replaceNewlinesInQuotedNodes(code);
        code = code.replaceAll("(?i)<br\\s*/?>", "&lt;br/&gt;");

        // 7. Repair unclosed quotes at end of node labels
        String[] lines = code.split("\n");
        for (int j = 0; j < lines.length; j++) {
            lines[j] = repairLineNodeQuotes(lines[j]);
        }
        code = String.join("\n", lines);

        // 8. Collapse excessive blank lines
        return code.replaceAll("\\n{3,}", "\n\n").trim() + "\n";
    }

    private static int findClosingFence(String text, int fromIndex) {
        int idx = fromIndex;
        while (idx < text.length()) {
            int candidate = text.indexOf(END_MARKER, idx);
            if (candidate == -1) {
                return -1;
            }
            boolean atLineStart = candidate == 0 || text.charAt(candidate - 1) == '\n';
            int afterFence = candidate + END_MARKER.length();
            boolean onlyWhitespaceAfter = afterFence >= text.length()
                    || text.charAt(afterFence) == '\n'
                    || text.charAt(afterFence) == ' '
                    || text.charAt(afterFence) == '\t';
            if (atLineStart && onlyWhitespaceAfter) {
                return candidate;
            }
            // Also accept inline closing ``` if followed by EOF or newline
            if (afterFence >= text.length() || text.charAt(afterFence) == '\n') {
                return candidate;
            }
            idx = candidate + END_MARKER.length();
        }
        return -1;
    }

    private static String repairLineNodeQuotes(String line) {
        int indentIdx = 0;
        while (indentIdx < line.length() && Character.isWhitespace(line.charAt(indentIdx))) {
            indentIdx++;
        }
        String indent = line.substring(0, indentIdx);
        String trimmed = line.substring(indentIdx);

        int lastBracketQuote = trimmed.lastIndexOf("[\"");
        int lastBraceQuote = trimmed.lastIndexOf("{\"");
        int lastParenQuote = trimmed.lastIndexOf("(\"");
        int max = Math.max(lastBracketQuote, Math.max(lastBraceQuote, lastParenQuote));

        if (max != -1) {
            if (max == lastBracketQuote) {
                trimmed = closeQuotedDelimiter(trimmed, lastBracketQuote, "\"]");
            } else if (max == lastBraceQuote) {
                trimmed = closeQuotedDelimiter(trimmed, lastBraceQuote, "\"}");
            } else {
                trimmed = closeQuotedDelimiter(trimmed, lastParenQuote, "\")");
            }
        }
        return indent + trimmed;
    }

    private static String closeQuotedDelimiter(String line, int startIdx, String closingToken) {
        String sub = line.substring(startIdx);
        if (sub.contains(closingToken)) {
            return line;
        }
        String inner = line.substring(startIdx + 2);
        String bracketChar = closingToken.substring(1);
        if (inner.endsWith(bracketChar)) {
            inner = inner.substring(0, inner.length() - 1);
        }
        if (inner.endsWith("\"")) {
            inner = inner.substring(0, inner.length() - 1);
        }
        inner = inner.replace("\"", "'");
        return line.substring(0, startIdx + 2) + inner + closingToken;
    }

    private static String replaceNewlinesInQuotedNodes(String code) {
        StringBuilder result = new StringBuilder(code.length());
        int i = 0;
        while (i < code.length()) {
            if (i + 1 < code.length()) {
                char open = code.charAt(i);
                char next = code.charAt(i + 1);
                if (next == '"' && (open == '[' || open == '{' || open == '(')) {
                    String closeSeq = switch (open) {
                        case '[' -> "\"]";
                        case '{' -> "\"}";
                        default -> "\")";
                    };
                    int end = code.indexOf(closeSeq, i + 2);
                    if (end != -1) {
                        String inside = code.substring(i + 2, end)
                                .replace("\n", "&lt;br/&gt;")
                                .replace("\r", "")
                                .replace("\"", "'")
                                .replace("<", "&lt;")
                                .replace(">", "&gt;");
                        result.append(open).append('"').append(inside).append(closeSeq);
                        i = end + 2;
                        continue;
                    }
                }
            }
            result.append(code.charAt(i));
            i++;
        }
        return result.toString();
    }
}
