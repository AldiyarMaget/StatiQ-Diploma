package io.statiq.api;

import io.statiq.llm.ChatMessageTurn;
import io.statiq.llm.LlmClientOrchestrator;
import io.statiq.llm.LlmProviderException;
import io.statiq.llm.MermaidPostProcessor;
import io.statiq.llm.PromptBuilder;
import io.statiq.retrieval.RetrievalResult;
import io.statiq.retrieval.RetrievalService;
import io.statiq.routing.LocalIntentRouter;
import io.statiq.routing.RoutingResult;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

/**
 * Conversational RAG query endpoint orchestrating single-pass semantic routing,
 * hybrid RRF retrieval, persona-aware prompting, multi-provider LLM generation,
 * and Mermaid diagram sanitization (FR-03..FR-08).
 */
@RestController
@RequestMapping("/api")
@CrossOrigin(origins = "${statiq.cors.allowed-origins:http://localhost:5173,http://localhost:3000}")
public class ChatController {

    private static final Logger log = LoggerFactory.getLogger(ChatController.class);

    private final LocalIntentRouter intentRouter;
    private final RetrievalService retrievalService;
    private final PromptBuilder promptBuilder;
    private final LlmClientOrchestrator llmOrchestrator;
    private final MermaidPostProcessor mermaidPostProcessor;

    public ChatController(
            LocalIntentRouter intentRouter,
            RetrievalService retrievalService,
            PromptBuilder promptBuilder,
            LlmClientOrchestrator llmOrchestrator,
            MermaidPostProcessor mermaidPostProcessor
    ) {
        this.intentRouter = Objects.requireNonNull(intentRouter, "intentRouter must not be null");
        this.retrievalService = Objects.requireNonNull(retrievalService, "retrievalService must not be null");
        this.promptBuilder = Objects.requireNonNull(promptBuilder, "promptBuilder must not be null");
        this.llmOrchestrator = Objects.requireNonNull(llmOrchestrator, "llmOrchestrator must not be null");
        this.mermaidPostProcessor = Objects.requireNonNull(mermaidPostProcessor, "mermaidPostProcessor must not be null");
    }

    @PostMapping("/chat")
    public ResponseEntity<?> chat(@RequestBody(required = false) ChatRequest request) {
        if (request == null || request.question() == null || request.question().isBlank()) {
            return ResponseEntity.badRequest()
                    .body(new ChatErrorResponse("Field 'question' must not be blank", HttpStatus.BAD_REQUEST.value()));
        }

        long startNanos = System.nanoTime();
        String question = request.question().trim();
        String mode = request.normalizedMode();
        List<ChatMessageTurn> history = request.resolvedHistory();

        RoutingResult routing = intentRouter.route(question);
        RetrievalResult retrieval = retrievalService.retrieve(question, routing);

        if (retrieval.chunks().isEmpty()) {
            long latencyMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startNanos);
            log.info("No relevant chunks retrieved for query (intent={}); returning deterministic refusal.",
                    routing.intent());
            return ResponseEntity.ok(new ChatResponse(
                    PromptBuilder.INSUFFICIENT_CONTEXT_MARKER,
                    routing.intent().name(),
                    List.of(),
                    latencyMs
            ));
        }

        String systemPrompt = promptBuilder.buildSystemPrompt(mode);
        String userPrompt = promptBuilder.buildUserPrompt(question, retrieval.chunks(), mode);
        String rawAnswer = llmOrchestrator.generate(systemPrompt, userPrompt, history);

        if (rawAnswer == null || rawAnswer.contains(PromptBuilder.INSUFFICIENT_CONTEXT_MARKER)) {
            long latencyMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startNanos);
            return ResponseEntity.ok(new ChatResponse(
                    PromptBuilder.INSUFFICIENT_CONTEXT_MARKER,
                    routing.intent().name(),
                    List.of(),
                    latencyMs
            ));
        }

        String sanitizedMermaid = mermaidPostProcessor.sanitize(rawAnswer);
        String finalAnswer = promptBuilder.enforcePersonaAndCitations(sanitizedMermaid, mode, retrieval.sources());
        List<String> finalSources = PromptBuilder.INSUFFICIENT_CONTEXT_MARKER.equals(finalAnswer)
                ? List.of()
                : retrieval.sources();

        long latencyMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startNanos);
        log.debug("Processed /api/chat in {}ms (intent={}, mode={}, sources={})",
                latencyMs, routing.intent(), mode, finalSources);

        return ResponseEntity.ok(new ChatResponse(
                finalAnswer,
                routing.intent().name(),
                finalSources,
                latencyMs
        ));
    }

    @ExceptionHandler(LlmProviderException.class)
    public ResponseEntity<ChatErrorResponse> handleLlmProviderException(LlmProviderException ex) {
        log.error("LLM orchestration failed: {}", ex.getMessage());
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ChatErrorResponse(ex.getMessage(), HttpStatus.SERVICE_UNAVAILABLE.value()));
    }
}
