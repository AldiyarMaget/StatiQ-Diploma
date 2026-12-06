package io.statiq.ingestion;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Two-tier structural Markdown chunker (FR-02).
 *
 * <p>Tier 1 segments documents along {@code #}, {@code ##}, and {@code ###} heading boundaries while
 * maintaining complete breadcrumb paths. Tier 2 bounds any section exceeding 450 WordPiece tokens
 * using recursive windowing (400-token target window, 50-token overlap) measured by the E5-Small-v2
 * WordPiece tokenizer.
 */
@Component
public class DocumentIndexer {

    private static final Logger log = LoggerFactory.getLogger(DocumentIndexer.class);

    public static final String DOC_TYPE_RBAC = "RBAC_MATRIX";
    public static final String DOC_TYPE_REGULATION = "REGULATION_DOC";

    private static final Pattern HEADER_PATTERN = Pattern.compile("^(#{1,3})\\s+(.+?)\\s*$");
    private static final Pattern PARAGRAPH_SPLIT = Pattern.compile("\\R\\s*\\R+");
    private static final Pattern LINE_SPLIT = Pattern.compile("\\R");
    private static final Pattern SENTENCE_SPLIT = Pattern.compile("(?<=[.!?])\\s+");
    private static final Pattern WORD_SPLIT = Pattern.compile("\\s+");

    private final WordPieceTokenCounter tokenCounter;
    private final int maxChunkTokens;
    private final int windowTokens;
    private final int overlapTokens;

    @Autowired
    public DocumentIndexer(WordPieceTokenCounter tokenCounter, IngestionProperties properties) {
        this(
                tokenCounter,
                properties.getMaxChunkTokens(),
                properties.getWindowTokens(),
                properties.getOverlapTokens()
        );
    }

    DocumentIndexer(WordPieceTokenCounter tokenCounter, int maxChunkTokens, int windowTokens, int overlapTokens) {
        this.tokenCounter = Objects.requireNonNull(tokenCounter, "tokenCounter must not be null");
        if (maxChunkTokens <= 0 || windowTokens <= 0 || windowTokens > maxChunkTokens) {
            throw new IllegalArgumentException("Invalid token chunk limits: max=" + maxChunkTokens + ", window=" + windowTokens);
        }
        if (overlapTokens < 0 || overlapTokens >= windowTokens) {
            throw new IllegalArgumentException("Invalid overlapTokens: " + overlapTokens);
        }
        this.maxChunkTokens = maxChunkTokens;
        this.windowTokens = windowTokens;
        this.overlapTokens = overlapTokens;
    }

    public List<IngestedChunk> indexMarkdown(Path file, String sourceFile) throws IOException {
        Objects.requireNonNull(file, "file must not be null");
        Objects.requireNonNull(sourceFile, "sourceFile must not be null");
        String markdown = Files.readString(file, StandardCharsets.UTF_8);
        return indexMarkdown(markdown, sourceFile);
    }

    public List<IngestedChunk> indexMarkdown(String markdown, String sourceFile) {
        Objects.requireNonNull(markdown, "markdown must not be null");
        Objects.requireNonNull(sourceFile, "sourceFile must not be null");

        String docType = resolveDocType(sourceFile);
        List<MarkdownSection> sections = splitByHeadersTier1(markdown, fallbackRootTitle(sourceFile));
        List<IngestedChunk> chunks = new ArrayList<>();

        for (MarkdownSection section : sections) {
            int tokenCount = tokenCounter.countTokens(section.content());
            if (tokenCount <= maxChunkTokens) {
                chunks.add(buildChunk(sourceFile, docType, section.breadcrumb(), section.content(), 0, tokenCount, false));
                continue;
            }

            List<String> windowedTexts = splitIntoBoundedWindowsTier2(section.content());
            for (int i = 0; i < windowedTexts.size(); i++) {
                String windowText = windowedTexts.get(i);
                int windowTokenCount = tokenCounter.countTokens(windowText);
                chunks.add(buildChunk(sourceFile, docType, section.breadcrumb(), windowText, i, windowTokenCount, true));
            }
        }

        log.info("Indexed Markdown '{}' (docType={}) into {} chunks", sourceFile, docType, chunks.size());
        return chunks;
    }

    public static String resolveDocType(String sourceFile) {
        String fileName = Path.of(sourceFile).getFileName().toString();
        return "ROLES.md".equalsIgnoreCase(fileName) ? DOC_TYPE_RBAC : DOC_TYPE_REGULATION;
    }

    private IngestedChunk buildChunk(
            String sourceFile,
            String docType,
            String sectionPath,
            String content,
            int chunkIndex,
            int tokenCount,
            boolean windowed
    ) {
        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("chunkIndex", chunkIndex);
        metadata.put("tokenCount", tokenCount);
        metadata.put("windowed", windowed);
        return new IngestedChunk(sourceFile, docType, sectionPath, content, metadata);
    }

    /**
     * Tier 1: Splits Markdown on {@code #}, {@code ##}, {@code ###} headings outside fenced code blocks
     * and constructs {@code H1 > H2 > H3} breadcrumb paths.
     */
    private List<MarkdownSection> splitByHeadersTier1(String markdown, String defaultRoot) {
        List<MarkdownSection> sections = new ArrayList<>();
        String[] headings = new String[3];
        StringBuilder currentBody = new StringBuilder();
        String currentHeadingLine = null;
        String currentBreadcrumb = defaultRoot;

        boolean inFence = false;
        String fenceMarker = null;

        String[] lines = markdown.split("\\R", -1);
        for (String line : lines) {
            String trimmed = line.stripLeading();
            if (trimmed.startsWith("```") || trimmed.startsWith("~~~")) {
                String marker = trimmed.substring(0, 3);
                if (!inFence) {
                    inFence = true;
                    fenceMarker = marker;
                } else if (marker.equals(fenceMarker)) {
                    inFence = false;
                    fenceMarker = null;
                }
                appendLine(currentBody, line);
                continue;
            }

            if (!inFence) {
                Matcher headerMatcher = HEADER_PATTERN.matcher(trimmed);
                if (headerMatcher.matches()) {
                    flushSection(sections, currentBreadcrumb, currentHeadingLine, currentBody);

                    int level = headerMatcher.group(1).length();
                    String title = cleanHeadingTitle(headerMatcher.group(2));
                    headings[level - 1] = title;
                    for (int i = level; i < headings.length; i++) {
                        headings[i] = null;
                    }
                    currentHeadingLine = line.trim();
                    currentBreadcrumb = buildBreadcrumb(headings, defaultRoot);
                    currentBody.setLength(0);
                    continue;
                }
            }

            appendLine(currentBody, line);
        }

        flushSection(sections, currentBreadcrumb, currentHeadingLine, currentBody);
        return sections;
    }

    private void flushSection(
            List<MarkdownSection> sections,
            String breadcrumb,
            String headingLine,
            StringBuilder body
    ) {
        String bodyText = body.toString().trim();
        if (bodyText.isEmpty()) {
            return;
        }
        String fullContent = (headingLine != null && !headingLine.isBlank())
                ? headingLine + "\n\n" + bodyText
                : bodyText;
        sections.add(new MarkdownSection(breadcrumb, fullContent));
    }

    /**
     * Tier 2: Recursively breaks oversized sections into bounded semantic pieces and packs overlapping
     * windows ({@code windowTokens = 400}, {@code overlapTokens = 50}), verifying after assembly that
     * every chunk strictly satisfies {@code tokenCounter.countTokens(chunk) <= maxChunkTokens}.
     */
    private List<String> splitIntoBoundedWindowsTier2(String sectionText) {
        int unitTarget = Math.max(overlapTokens * 2, Math.min(windowTokens / 2, 120));
        List<TextPiece> pieces = decomposeRecursively(sectionText.trim(), "", unitTarget);
        if (pieces.isEmpty()) {
            return List.of();
        }

        List<String> windows = new ArrayList<>();
        int startIdx = 0;

        while (startIdx < pieces.size()) {
            StringBuilder assembled = new StringBuilder(pieces.get(startIdx).text());
            int endIdx = startIdx + 1;

            while (endIdx < pieces.size()) {
                TextPiece next = pieces.get(endIdx);
                String candidate = assembled + next.separatorBefore() + next.text();
                if (tokenCounter.countTokens(candidate) <= windowTokens) {
                    assembled.setLength(0);
                    assembled.append(candidate);
                    endIdx++;
                } else {
                    break;
                }
            }

            // Mandatory final token check after window + overlap assembly
            String finalized = assembled.toString().trim();
            while (endIdx > startIdx + 1 && tokenCounter.countTokens(finalized) > maxChunkTokens) {
                endIdx--;
                finalized = joinPieces(pieces, startIdx, endIdx).trim();
            }
            if (tokenCounter.countTokens(finalized) > maxChunkTokens) {
                List<String> hardSlices = splitTextStrictlyWithinLimit(finalized, maxChunkTokens);
                windows.addAll(hardSlices);
            } else if (!finalized.isEmpty()) {
                windows.add(finalized);
            }

            if (endIdx >= pieces.size()) {
                break;
            }

            int nextStart = computeOverlapStartIndex(pieces, startIdx, endIdx);
            startIdx = Math.max(startIdx + 1, nextStart);
        }

        return windows;
    }

    private int computeOverlapStartIndex(List<TextPiece> pieces, int startIdx, int endIdx) {
        if (overlapTokens <= 0 || endIdx - startIdx <= 1) {
            return endIdx;
        }
        int candidateStart = endIdx;
        String tail = "";
        for (int idx = endIdx - 1; idx > startIdx; idx--) {
            String nextTail = tail.isEmpty()
                    ? pieces.get(idx).text()
                    : pieces.get(idx).text() + pieces.get(idx + 1).separatorBefore() + tail;
            if (tokenCounter.countTokens(nextTail) <= overlapTokens) {
                tail = nextTail;
                candidateStart = idx;
            } else {
                break;
            }
        }
        return candidateStart;
    }

    private List<TextPiece> decomposeRecursively(String text, String initialSeparator, int softUnitLimit) {
        if (text == null || text.isBlank()) {
            return List.of();
        }
        String trimmed = text.trim();
        if (tokenCounter.countTokens(trimmed) <= softUnitLimit) {
            return List.of(new TextPiece(initialSeparator, trimmed));
        }

        List<TextPiece> splitByParagraphs = splitByRegex(trimmed, PARAGRAPH_SPLIT, "\n\n", initialSeparator);
        if (splitByParagraphs.size() > 1) {
            return expandPieces(splitByParagraphs, softUnitLimit);
        }

        List<TextPiece> splitByLines = splitByRegex(trimmed, LINE_SPLIT, "\n", initialSeparator);
        if (splitByLines.size() > 1) {
            return expandPieces(splitByLines, softUnitLimit);
        }

        List<TextPiece> splitBySentences = splitByRegex(trimmed, SENTENCE_SPLIT, " ", initialSeparator);
        if (splitBySentences.size() > 1) {
            return expandPieces(splitBySentences, softUnitLimit);
        }

        List<TextPiece> splitByWords = splitByRegex(trimmed, WORD_SPLIT, " ", initialSeparator);
        if (splitByWords.size() > 1) {
            List<TextPiece> result = new ArrayList<>();
            for (TextPiece wordPiece : splitByWords) {
                if (tokenCounter.countTokens(wordPiece.text()) <= windowTokens) {
                    result.add(wordPiece);
                } else {
                    List<String> slices = splitTextStrictlyWithinLimit(wordPiece.text(), windowTokens);
                    for (int i = 0; i < slices.size(); i++) {
                        String sep = (i == 0) ? wordPiece.separatorBefore() : "";
                        result.add(new TextPiece(sep, slices.get(i)));
                    }
                }
            }
            return result;
        }

        List<String> slices = splitTextStrictlyWithinLimit(trimmed, windowTokens);
        List<TextPiece> charPieces = new ArrayList<>(slices.size());
        for (int i = 0; i < slices.size(); i++) {
            charPieces.add(new TextPiece(i == 0 ? initialSeparator : "", slices.get(i)));
        }
        return charPieces;
    }

    private List<TextPiece> expandPieces(List<TextPiece> rawPieces, int softUnitLimit) {
        List<TextPiece> expanded = new ArrayList<>();
        for (TextPiece piece : rawPieces) {
            if (tokenCounter.countTokens(piece.text()) <= softUnitLimit) {
                expanded.add(piece);
            } else {
                expanded.addAll(decomposeRecursively(piece.text(), piece.separatorBefore(), softUnitLimit));
            }
        }
        return expanded;
    }

    private List<TextPiece> splitByRegex(
            String text,
            Pattern separatorPattern,
            String joinSeparator,
            String initialSeparator
    ) {
        String[] parts = separatorPattern.split(text);
        List<TextPiece> result = new ArrayList<>(parts.length);
        for (String part : parts) {
            String trimmed = part.trim();
            if (!trimmed.isEmpty()) {
                String sep = result.isEmpty() ? initialSeparator : joinSeparator;
                result.add(new TextPiece(sep, trimmed));
            }
        }
        return result;
    }

    private List<String> splitTextStrictlyWithinLimit(String text, int tokenLimit) {
        List<String> slices = new ArrayList<>();
        int start = 0;
        while (start < text.length()) {
            int low = start + 1;
            int high = text.length();
            int bestEnd = low;

            while (low <= high) {
                int mid = (low + high) >>> 1;
                String candidate = text.substring(start, mid);
                if (tokenCounter.countTokens(candidate) <= tokenLimit) {
                    bestEnd = mid;
                    low = mid + 1;
                } else {
                    high = mid - 1;
                }
            }

            if (bestEnd <= start) {
                bestEnd = start + 1;
            }
            slices.add(text.substring(start, bestEnd));
            start = bestEnd;
        }
        return slices;
    }

    private static String joinPieces(List<TextPiece> pieces, int startIdx, int endIdx) {
        StringBuilder sb = new StringBuilder();
        for (int i = startIdx; i < endIdx; i++) {
            if (i > startIdx) {
                sb.append(pieces.get(i).separatorBefore());
            }
            sb.append(pieces.get(i).text());
        }
        return sb.toString();
    }

    private static void appendLine(StringBuilder sb, String line) {
        if (!sb.isEmpty()) {
            sb.append('\n');
        }
        sb.append(line);
    }

    private static String cleanHeadingTitle(String rawTitle) {
        return rawTitle.replaceAll("\\s+#+\\s*$", "").trim();
    }

    private static String buildBreadcrumb(String[] headings, String defaultRoot) {
        List<String> parts = new ArrayList<>(3);
        for (String heading : headings) {
            if (heading != null && !heading.isBlank()) {
                parts.add(heading);
            }
        }
        return parts.isEmpty() ? defaultRoot : String.join(" > ", parts);
    }

    private static String fallbackRootTitle(String sourceFile) {
        String name = Path.of(sourceFile).getFileName().toString();
        int dot = name.lastIndexOf('.');
        return (dot > 0 ? name.substring(0, dot) : name).toUpperCase(Locale.ROOT);
    }

    private record MarkdownSection(String breadcrumb, String content) {
    }

    private record TextPiece(String separatorBefore, String text) {
    }
}
