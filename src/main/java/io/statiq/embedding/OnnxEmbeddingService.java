package io.statiq.embedding;

import dev.langchain4j.data.embedding.Embedding;
import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.embedding.onnx.e5smallv2q.E5SmallV2QuantizedEmbeddingModel;
import dev.langchain4j.model.output.Response;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Isolates ONNX Runtime JNI embedding calls inside a dedicated fixed pool of OS platform threads
 * so Project Loom virtual threads never pin carrier threads during native vectorization.
 */
@Service
public class OnnxEmbeddingService {

    private static final Logger log = LoggerFactory.getLogger(OnnxEmbeddingService.class);

    private final EmbeddingModel embeddingModel;
    private final EmbeddingProperties properties;
    private final ExecutorService onnxExecutor;

    @Autowired
    public OnnxEmbeddingService(EmbeddingProperties properties) {
        this(new E5SmallV2QuantizedEmbeddingModel(), properties);
    }

    OnnxEmbeddingService(EmbeddingModel embeddingModel) {
        this(embeddingModel, new EmbeddingProperties());
    }

    OnnxEmbeddingService(EmbeddingModel embeddingModel, EmbeddingProperties properties) {
        this.embeddingModel = Objects.requireNonNull(embeddingModel, "embeddingModel must not be null");
        this.properties = Objects.requireNonNull(properties, "properties must not be null");

        int threads = properties.getPoolSize() > 0
                ? properties.getPoolSize()
                : Math.max(1, Runtime.getRuntime().availableProcessors());

        AtomicInteger threadSequence = new AtomicInteger(1);
        ThreadFactory platformThreadFactory = runnable -> Thread.ofPlatform()
                .name("onnx-embedding-" + threadSequence.getAndIncrement())
                .unstarted(runnable);

        this.onnxExecutor = Executors.newFixedThreadPool(threads, platformThreadFactory);
        log.info("Initialized ONNX embedding executor with {} platform threads (model={}, dimension={})",
                threads, properties.getModelName(), properties.getDimension());
    }

    public float[] embedQuery(String query) {
        return embed(query, EmbeddingInputType.QUERY);
    }

    public float[] embedPassage(String passage) {
        return embed(passage, EmbeddingInputType.PASSAGE);
    }

    public float[] embed(String text, EmbeddingInputType inputType) {
        Objects.requireNonNull(text, "text must not be null");
        Objects.requireNonNull(inputType, "inputType must not be null");

        String prefixed = applyPrefix(text, inputType);
        return embedRawOnPlatformPool(prefixed).content().vector();
    }

    public List<float[]> embedPassages(List<String> passages) {
        return embedAllPassages(passages);
    }

    public List<float[]> embedAllPassages(List<String> passages) {
        return embedAll(passages, EmbeddingInputType.PASSAGE);
    }

    public List<float[]> embedAll(List<String> texts, EmbeddingInputType inputType) {
        Objects.requireNonNull(inputType, "inputType must not be null");
        if (texts == null || texts.isEmpty()) {
            return List.of();
        }

        List<TextSegment> segments = texts.stream()
                .map(text -> {
                    Objects.requireNonNull(text, "batch text element must not be null");
                    return TextSegment.from(applyPrefix(text, inputType));
                })
                .toList();

        return embedAllRawOnPlatformPool(segments).content().stream()
                .map(Embedding::vector)
                .toList();
    }

    Response<Embedding> embedRawOnPlatformPool(String text) {
        Objects.requireNonNull(text, "text must not be null");
        return executeOnPlatformPool(() -> embeddingModel.embed(text));
    }

    Response<List<Embedding>> embedAllRawOnPlatformPool(List<TextSegment> segments) {
        Objects.requireNonNull(segments, "segments must not be null");
        return executeOnPlatformPool(() -> embeddingModel.embedAll(segments));
    }

    public String getModelName() {
        return properties.getModelName();
    }

    public int getDimension() {
        return properties.getDimension();
    }

    private String applyPrefix(String text, EmbeddingInputType inputType) {
        String prefix = switch (inputType) {
            case QUERY -> properties.getQueryPrefix();
            case PASSAGE -> properties.getPassagePrefix();
        };
        if (prefix == null || prefix.isEmpty() || text.startsWith(prefix)) {
            return text;
        }
        return prefix + text;
    }

    private <T> T executeOnPlatformPool(Callable<T> task) {
        try {
            return onnxExecutor.submit(task).get();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while awaiting ONNX embedding task", ex);
        } catch (ExecutionException ex) {
            Throwable cause = ex.getCause() != null ? ex.getCause() : ex;
            throw new IllegalStateException("ONNX embedding computation failed", cause);
        }
    }

    @PreDestroy
    public void shutdown() {
        onnxExecutor.shutdown();
        try {
            if (!onnxExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                onnxExecutor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            onnxExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
