package io.statiq.ingestion;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/**
 * Two-pass streaming OpenAPI 3.0 / Swagger 2.0 AST parser (FR-01, NFR-03).
 *
 * <p>Pass 1 streams {@code components/*} (and Swagger 2.0 {@code definitions}) into an in-memory lookup
 * registry while skipping {@code paths}. Pass 2 streams {@code paths} operation-by-operation, resolving
 * {@code $ref} pointers across parameters, request bodies, responses, and composition keywords
 * ({@code allOf}, {@code oneOf}, {@code anyOf}) with active-branch cycle detection and backtracking.
 */
@Component
public class SwaggerSplitter {

    private static final Logger log = LoggerFactory.getLogger(SwaggerSplitter.class);

    public static final String DOC_TYPE_OPENAPI = "OPENAPI_OPERATION";

    private static final Set<String> HTTP_METHODS = Set.of(
            "get", "post", "put", "delete", "patch", "options", "head", "trace"
    );

    private static final Set<String> COMPONENT_SECTIONS = Set.of(
            "schemas", "parameters", "requestBodies", "responses", "headers"
    );

    private static final Set<String> COMPOSITION_KEYWORDS = Set.of("allOf", "oneOf", "anyOf");

    private final ObjectMapper jsonMapper;
    private final ObjectMapper yamlMapper;
    private final int maxSchemaDepth;

    @Autowired
    public SwaggerSplitter(ObjectMapper jsonMapper, IngestionProperties properties) {
        this(jsonMapper, properties.getMaxSchemaDepth());
    }

    SwaggerSplitter(ObjectMapper jsonMapper, int maxSchemaDepth) {
        this.jsonMapper = Objects.requireNonNull(jsonMapper, "jsonMapper must not be null")
                .copy()
                .enable(SerializationFeature.INDENT_OUTPUT);
        this.yamlMapper = new ObjectMapper(new YAMLFactory());
        if (maxSchemaDepth < 1) {
            throw new IllegalArgumentException("maxSchemaDepth must be >= 1");
        }
        this.maxSchemaDepth = maxSchemaDepth;
    }

    /**
     * Checks via lightweight top-level streaming whether a file is an OpenAPI/Swagger specification.
     */
    public boolean isOpenApiFile(Path file) {
        if (file == null || !Files.isRegularFile(file)) {
            return false;
        }
        String fileName = file.getFileName().toString().toLowerCase(Locale.ROOT);
        if (!isSupportedExtension(fileName)) {
            return false;
        }
        boolean yaml = isYamlExtension(fileName);
        try (Reader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            return hasOpenApiTopLevelKeys(reader, yaml);
        } catch (IOException ex) {
            log.warn("Unable to inspect potential OpenAPI file '{}': {}", file, ex.getMessage());
            return false;
        }
    }

    public boolean isOpenApiContent(String content, String fileName) {
        if (content == null || content.isBlank()) {
            return false;
        }
        boolean yaml = isYamlContent(content, fileName);
        try (Reader reader = new StringReader(content)) {
            return hasOpenApiTopLevelKeys(reader, yaml);
        } catch (IOException ex) {
            return false;
        }
    }

    /**
     * Parses an OpenAPI specification file into one atomic {@link IngestedChunk} per HTTP operation.
     */
    public List<IngestedChunk> split(Path file, String sourceFile) throws IOException {
        Objects.requireNonNull(file, "file must not be null");
        Objects.requireNonNull(sourceFile, "sourceFile must not be null");
        boolean yaml = isYamlExtension(file.getFileName().toString().toLowerCase(Locale.ROOT));
        ObjectMapper activeMapper = yaml ? yamlMapper : jsonMapper;

        Map<String, JsonNode> componentRegistry;
        try (Reader pass1Reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            componentRegistry = indexComponentsPass1(pass1Reader, activeMapper);
        }
        try (Reader pass2Reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            return extractOperationsPass2(pass2Reader, activeMapper, componentRegistry, sourceFile);
        }
    }

    /**
     * Parses raw OpenAPI JSON or YAML content into one atomic {@link IngestedChunk} per HTTP operation.
     */
    public List<IngestedChunk> split(String rawSpec, String sourceFile) throws IOException {
        Objects.requireNonNull(rawSpec, "rawSpec must not be null");
        Objects.requireNonNull(sourceFile, "sourceFile must not be null");
        boolean yaml = isYamlContent(rawSpec, sourceFile);
        ObjectMapper activeMapper = yaml ? yamlMapper : jsonMapper;

        Map<String, JsonNode> componentRegistry = indexComponentsPass1(new StringReader(rawSpec), activeMapper);
        return extractOperationsPass2(new StringReader(rawSpec), activeMapper, componentRegistry, sourceFile);
    }

    private boolean hasOpenApiTopLevelKeys(Reader reader, boolean yaml) throws IOException {
        ObjectMapper activeMapper = yaml ? yamlMapper : jsonMapper;
        try (JsonParser parser = activeMapper.createParser(reader)) {
            JsonToken first = parser.nextToken();
            if (first != JsonToken.START_OBJECT) {
                return false;
            }
            boolean hasVersionKey = false;
            boolean hasPathsKey = false;
            while (parser.nextToken() != JsonToken.END_OBJECT) {
                if (parser.currentToken() != JsonToken.FIELD_NAME) {
                    continue;
                }
                String fieldName = parser.currentName();
                parser.nextToken();
                if ("openapi".equals(fieldName) || "swagger".equals(fieldName)) {
                    hasVersionKey = true;
                } else if ("paths".equals(fieldName)) {
                    hasPathsKey = true;
                }
                parser.skipChildren();
                if (hasVersionKey && hasPathsKey) {
                    return true;
                }
            }
            return hasVersionKey && hasPathsKey;
        }
    }

    /**
     * Pass 1: Stream through top-level keys, indexing {@code components/*} and {@code definitions}
     * while skipping {@code paths} to avoid building a full DOM tree.
     */
    private Map<String, JsonNode> indexComponentsPass1(Reader reader, ObjectMapper activeMapper) throws IOException {
        Map<String, JsonNode> registry = new HashMap<>();
        try (JsonParser parser = activeMapper.createParser(reader)) {
            if (parser.nextToken() != JsonToken.START_OBJECT) {
                return registry;
            }
            while (parser.nextToken() != JsonToken.END_OBJECT) {
                if (parser.currentToken() != JsonToken.FIELD_NAME) {
                    continue;
                }
                String topField = parser.currentName();
                JsonToken valueToken = parser.nextToken();
                if ("components".equals(topField) && valueToken == JsonToken.START_OBJECT) {
                    readComponentsSection(parser, activeMapper, registry);
                } else if ("definitions".equals(topField) && valueToken == JsonToken.START_OBJECT) {
                    readNamedEntries(parser, activeMapper, "#/definitions/", registry);
                } else {
                    parser.skipChildren();
                }
            }
        }
        return registry;
    }

    private void readComponentsSection(
            JsonParser parser,
            ObjectMapper activeMapper,
            Map<String, JsonNode> registry
    ) throws IOException {
        while (parser.nextToken() != JsonToken.END_OBJECT) {
            if (parser.currentToken() != JsonToken.FIELD_NAME) {
                continue;
            }
            String sectionName = parser.currentName();
            JsonToken valueToken = parser.nextToken();
            if (COMPONENT_SECTIONS.contains(sectionName) && valueToken == JsonToken.START_OBJECT) {
                readNamedEntries(parser, activeMapper, "#/components/" + sectionName + "/", registry);
            } else {
                parser.skipChildren();
            }
        }
    }

    private void readNamedEntries(
            JsonParser parser,
            ObjectMapper activeMapper,
            String pointerPrefix,
            Map<String, JsonNode> registry
    ) throws IOException {
        while (parser.nextToken() != JsonToken.END_OBJECT) {
            if (parser.currentToken() != JsonToken.FIELD_NAME) {
                continue;
            }
            String entryName = parser.currentName();
            parser.nextToken();
            JsonNode entryNode = activeMapper.readTree(parser);
            if (entryNode != null) {
                registry.put(pointerPrefix + entryName, entryNode);
            }
        }
    }

    /**
     * Pass 2: Stream through {@code paths} one route at a time, isolating each HTTP operation
     * into an atomic {@link IngestedChunk}.
     */
    private List<IngestedChunk> extractOperationsPass2(
            Reader reader,
            ObjectMapper activeMapper,
            Map<String, JsonNode> componentRegistry,
            String sourceFile
    ) throws IOException {
        List<IngestedChunk> chunks = new ArrayList<>();
        try (JsonParser parser = activeMapper.createParser(reader)) {
            if (parser.nextToken() != JsonToken.START_OBJECT) {
                return chunks;
            }
            while (parser.nextToken() != JsonToken.END_OBJECT) {
                if (parser.currentToken() != JsonToken.FIELD_NAME) {
                    continue;
                }
                String topField = parser.currentName();
                JsonToken valueToken = parser.nextToken();
                if ("paths".equals(topField) && valueToken == JsonToken.START_OBJECT) {
                    streamPaths(parser, activeMapper, componentRegistry, sourceFile, chunks);
                } else {
                    parser.skipChildren();
                }
            }
        }
        log.info("Parsed OpenAPI spec '{}' into {} atomic operation chunks", sourceFile, chunks.size());
        return chunks;
    }

    private void streamPaths(
            JsonParser parser,
            ObjectMapper activeMapper,
            Map<String, JsonNode> componentRegistry,
            String sourceFile,
            List<IngestedChunk> chunks
    ) throws IOException {
        while (parser.nextToken() != JsonToken.END_OBJECT) {
            if (parser.currentToken() != JsonToken.FIELD_NAME) {
                continue;
            }
            String pathUrl = parser.currentName();
            JsonToken pathItemToken = parser.nextToken();
            if (pathItemToken != JsonToken.START_OBJECT) {
                parser.skipChildren();
                continue;
            }

            ArrayNode pathLevelParams = null;
            Map<String, ObjectNode> methodOperations = new LinkedHashMap<>();

            while (parser.nextToken() != JsonToken.END_OBJECT) {
                if (parser.currentToken() != JsonToken.FIELD_NAME) {
                    continue;
                }
                String fieldName = parser.currentName();
                JsonToken fieldToken = parser.nextToken();
                String lowerField = fieldName.toLowerCase(Locale.ROOT);

                if ("parameters".equals(lowerField) && fieldToken == JsonToken.START_ARRAY) {
                    JsonNode node = activeMapper.readTree(parser);
                    if (node instanceof ArrayNode arrayNode) {
                        pathLevelParams = arrayNode;
                    }
                } else if (HTTP_METHODS.contains(lowerField) && fieldToken == JsonToken.START_OBJECT) {
                    JsonNode opNode = activeMapper.readTree(parser);
                    if (opNode instanceof ObjectNode objectNode) {
                        methodOperations.put(lowerField.toUpperCase(Locale.ROOT), objectNode);
                    }
                } else {
                    parser.skipChildren();
                }
            }

            for (Map.Entry<String, ObjectNode> entry : methodOperations.entrySet()) {
                chunks.add(buildOperationChunk(
                        sourceFile,
                        pathUrl,
                        entry.getKey(),
                        entry.getValue(),
                        pathLevelParams,
                        componentRegistry
                ));
            }
        }
    }

    private IngestedChunk buildOperationChunk(
            String sourceFile,
            String path,
            String httpMethod,
            ObjectNode rawOperation,
            ArrayNode pathLevelParams,
            Map<String, JsonNode> componentRegistry
    ) {
        Set<String> visitedRefs = new LinkedHashSet<>();
        Set<String> cyclicRefsTerminated = new LinkedHashSet<>();

        ObjectNode mergedOperation = rawOperation.deepCopy();
        mergePathLevelParameters(mergedOperation, pathLevelParams);

        JsonNode resolvedOpNode = resolveNode(
                mergedOperation,
                0,
                true,
                componentRegistry,
                visitedRefs,
                cyclicRefsTerminated
        );

        ObjectNode operation = resolvedOpNode instanceof ObjectNode obj ? obj : mergedOperation;
        String operationId = optText(operation, "operationId");
        String summary = optText(operation, "summary");
        String description = optText(operation, "description");
        List<String> tags = extractStringList(operation.get("tags"));

        String sectionPath = path + " [" + httpMethod + "]";
        String content = formatOperationContent(
                httpMethod,
                path,
                operationId,
                tags,
                summary,
                description,
                operation.get("parameters"),
                operation.get("requestBody"),
                operation.get("responses")
        );

        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("httpMethod", httpMethod);
        metadata.put("path", path);
        metadata.put("operationId", operationId);
        metadata.put("tags", tags);
        metadata.put("cyclicRefsTerminated", List.copyOf(cyclicRefsTerminated));

        return new IngestedChunk(sourceFile, DOC_TYPE_OPENAPI, sectionPath, content, metadata);
    }

    private void mergePathLevelParameters(ObjectNode operation, ArrayNode pathLevelParams) {
        if (pathLevelParams == null || pathLevelParams.isEmpty()) {
            return;
        }
        ArrayNode combined = jsonMapper.createArrayNode();
        pathLevelParams.forEach(combined::add);
        JsonNode opParams = operation.get("parameters");
        if (opParams != null && opParams.isArray()) {
            opParams.forEach(combined::add);
        }
        operation.set("parameters", combined);
    }

    /**
     * Recursively resolves {@code $ref} pointers across the entire operation subtree
     * (parameters, requestBody, responses, properties, items, allOf, oneOf, anyOf).
     *
     * <p>{@code visitedRefs} tracks only the active branch stack and is removed in {@code finally}
     * so shared schemas used across sibling fields expand completely while cyclic pointers
     * terminate deterministically with {@code {"$ref_cycle": "..."}}.
     */
    private JsonNode resolveNode(
            JsonNode node,
            int schemaDepth,
            boolean atResolvedSchemaRoot,
            Map<String, JsonNode> componentRegistry,
            Set<String> visitedRefs,
            Set<String> cyclicRefsTerminated
    ) {
        if (node == null || node.isNull() || node.isValueNode()) {
            return node;
        }

        if (node.isArray()) {
            ArrayNode resolvedArray = jsonMapper.createArrayNode();
            for (JsonNode element : node) {
                resolvedArray.add(resolveNode(
                        element,
                        schemaDepth,
                        false,
                        componentRegistry,
                        visitedRefs,
                        cyclicRefsTerminated
                ));
            }
            return resolvedArray;
        }

        if (!node.isObject()) {
            return node;
        }

        JsonNode refNode = node.get("$ref");
        if (refNode != null && refNode.isTextual()) {
            String ref = refNode.asText();
            if (visitedRefs.contains(ref)) {
                cyclicRefsTerminated.add(ref);
                ObjectNode cycleMarker = jsonMapper.createObjectNode();
                cycleMarker.put("$ref_cycle", ref);
                return cycleMarker;
            }

            JsonNode target = componentRegistry.get(ref);
            if (target == null) {
                return node.deepCopy();
            }

            boolean isSchemaRef = ref.startsWith("#/components/schemas/") || ref.startsWith("#/definitions/");
            int nextDepth = isSchemaRef ? schemaDepth + 1 : schemaDepth;
            if (nextDepth > maxSchemaDepth) {
                ObjectNode truncated = jsonMapper.createObjectNode();
                truncated.put("$ref_truncated", ref);
                truncated.put("maxDepth", maxSchemaDepth);
                return truncated;
            }

            visitedRefs.add(ref);
            try {
                JsonNode resolvedTarget = resolveNode(
                        target,
                        nextDepth,
                        true,
                        componentRegistry,
                        visitedRefs,
                        cyclicRefsTerminated
                );
                return mergeRefSiblings(node, resolvedTarget);
            } finally {
                visitedRefs.remove(ref);
            }
        }

        boolean isInlineSchemaObject = !atResolvedSchemaRoot
                && (node.has("properties") || "object".equals(optText(node, "type")));
        int effectiveDepth = isInlineSchemaObject ? schemaDepth + 1 : schemaDepth;
        if (effectiveDepth > maxSchemaDepth) {
            ObjectNode truncated = jsonMapper.createObjectNode();
            truncated.put("$schema_truncated", "max_depth_" + maxSchemaDepth);
            return truncated;
        }

        ObjectNode resolvedObj = jsonMapper.createObjectNode();
        Iterator<Map.Entry<String, JsonNode>> fields = node.fields();
        while (fields.hasNext()) {
            Map.Entry<String, JsonNode> field = fields.next();
            String fieldName = field.getKey();
            JsonNode fieldValue = field.getValue();

            if ("properties".equals(fieldName) && fieldValue.isObject()) {
                ObjectNode resolvedProps = jsonMapper.createObjectNode();
                Iterator<Map.Entry<String, JsonNode>> propFields = fieldValue.fields();
                while (propFields.hasNext()) {
                    Map.Entry<String, JsonNode> prop = propFields.next();
                    resolvedProps.set(
                            prop.getKey(),
                            resolveNode(
                                    prop.getValue(),
                                    effectiveDepth,
                                    false,
                                    componentRegistry,
                                    visitedRefs,
                                    cyclicRefsTerminated
                            )
                    );
                }
                resolvedObj.set(fieldName, resolvedProps);
            } else if (COMPOSITION_KEYWORDS.contains(fieldName) && fieldValue.isArray()) {
                ArrayNode resolvedComposite = jsonMapper.createArrayNode();
                for (JsonNode member : fieldValue) {
                    resolvedComposite.add(resolveNode(
                            member,
                            effectiveDepth,
                            false,
                            componentRegistry,
                            visitedRefs,
                            cyclicRefsTerminated
                    ));
                }
                resolvedObj.set(fieldName, resolvedComposite);
            } else {
                resolvedObj.set(
                        fieldName,
                        resolveNode(
                                fieldValue,
                                effectiveDepth,
                                false,
                                componentRegistry,
                                visitedRefs,
                                cyclicRefsTerminated
                        )
                );
            }
        }
        return resolvedObj;
    }

    private JsonNode mergeRefSiblings(JsonNode refHolder, JsonNode resolvedTarget) {
        if (!(resolvedTarget instanceof ObjectNode targetObj) || refHolder.size() <= 1) {
            return resolvedTarget;
        }
        ObjectNode copy = targetObj.deepCopy();
        Iterator<Map.Entry<String, JsonNode>> siblings = refHolder.fields();
        while (siblings.hasNext()) {
            Map.Entry<String, JsonNode> entry = siblings.next();
            if (!"$ref".equals(entry.getKey()) && !copy.has(entry.getKey())) {
                copy.set(entry.getKey(), entry.getValue().deepCopy());
            }
        }
        return copy;
    }

    private String formatOperationContent(
            String httpMethod,
            String path,
            String operationId,
            List<String> tags,
            String summary,
            String description,
            JsonNode parameters,
            JsonNode requestBody,
            JsonNode responses
    ) {
        StringBuilder sb = new StringBuilder(512);
        sb.append("Endpoint: ").append(httpMethod).append(' ').append(path).append('\n');
        if (!operationId.isBlank()) {
            sb.append("Operation ID: ").append(operationId).append('\n');
        }
        if (!tags.isEmpty()) {
            sb.append("Tags: ").append(String.join(", ", tags)).append('\n');
        }
        if (!summary.isBlank()) {
            sb.append("Summary: ").append(summary).append('\n');
        }
        if (!description.isBlank() && !description.equals(summary)) {
            sb.append("Description: ").append(description).append('\n');
        }
        if (parameters != null && parameters.isArray() && !parameters.isEmpty()) {
            sb.append("\nParameters:\n").append(writePrettyJson(parameters)).append('\n');
        }
        if (requestBody != null && !requestBody.isNull()) {
            sb.append("\nRequest Body:\n").append(writePrettyJson(requestBody)).append('\n');
        }
        if (responses != null && !responses.isNull()) {
            sb.append("\nResponses:\n").append(writePrettyJson(responses)).append('\n');
        }
        return sb.toString().trim();
    }

    private String writePrettyJson(JsonNode node) {
        try {
            return jsonMapper.writeValueAsString(node);
        } catch (JsonProcessingException ex) {
            return node.toString();
        }
    }

    private static List<String> extractStringList(JsonNode node) {
        if (node == null || !node.isArray()) {
            return List.of();
        }
        List<String> values = new ArrayList<>();
        for (JsonNode element : node) {
            if (element.isTextual()) {
                String text = element.asText().trim();
                if (!text.isEmpty()) {
                    values.add(text);
                }
            }
        }
        return List.copyOf(values);
    }

    private static String optText(JsonNode node, String field) {
        if (node != null && node.has(field) && node.get(field).isTextual()) {
            return node.get(field).asText().trim();
        }
        return "";
    }

    private static boolean isSupportedExtension(String fileName) {
        return fileName.endsWith(".json") || fileName.endsWith(".yaml") || fileName.endsWith(".yml");
    }

    private static boolean isYamlExtension(String fileName) {
        return fileName.endsWith(".yaml") || fileName.endsWith(".yml");
    }

    private static boolean isYamlContent(String content, String fileName) {
        if (fileName != null) {
            String lower = fileName.toLowerCase(Locale.ROOT);
            if (isYamlExtension(lower)) {
                return true;
            }
            if (lower.endsWith(".json")) {
                return false;
            }
        }
        return !content.stripLeading().startsWith("{");
    }
}
