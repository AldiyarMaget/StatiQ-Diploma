package io.statiq.embedding;

import dev.langchain4j.data.embedding.Embedding;
import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.embedding.onnx.e5smallv2q.E5SmallV2QuantizedEmbeddingModel;
import dev.langchain4j.model.output.Response;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import static org.assertj.core.api.Assertions.assertThat;

class OnnxEmbeddingServiceTest {

    private static final E5SmallV2QuantizedEmbeddingModel REAL_MODEL = new E5SmallV2QuantizedEmbeddingModel();

    private OnnxEmbeddingService service;

    @AfterEach
    void tearDown() {
        if (service != null) {
            service.shutdown();
        }
    }

    @Test
    void embedQueryAndPassageRunOnPlatformThreadsWithE5Prefixes() throws Exception {
        RecordingEmbeddingModel spyModel = new RecordingEmbeddingModel(REAL_MODEL);
        service = new OnnxEmbeddingService(spyModel);

        try (ExecutorService virtualExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<float[]> queryFuture = virtualExecutor.submit(
                    () -> service.embedQuery("How to validate reporting package?")
            );
            Future<float[]> passageFuture = virtualExecutor.submit(
                    () -> service.embedPassage("Reporting packages transition from draft to validated.")
            );

            float[] queryVector = queryFuture.get();
            float[] passageVector = passageFuture.get();

            assertValidVector384(queryVector);
            assertValidVector384(passageVector);
        }

        assertThat(spyModel.invocations).hasSize(2);
        assertThat(spyModel.invocations)
                .allSatisfy(inv -> {
                    assertThat(inv.virtualThread()).isFalse();
                    assertThat(inv.threadName()).startsWith("onnx-embedding-");
                });
        assertThat(spyModel.invocations)
                .extracting(Invocation::inputs)
                .containsExactlyInAnyOrder(
                        List.of("query: How to validate reporting package?"),
                        List.of("passage: Reporting packages transition from draft to validated.")
                );
    }

    @Test
    void embedAllAppliesPassagePrefixAndIsolatesExecutionFromVirtualThread() throws Exception {
        RecordingEmbeddingModel spyModel = new RecordingEmbeddingModel(REAL_MODEL);
        service = new OnnxEmbeddingService(spyModel);

        List<String> passages = List.of(
                "First section describing authentication headers.",
                "passage: Already prefixed section describing error codes."
        );

        try (ExecutorService virtualExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<List<float[]>> batchFuture = virtualExecutor.submit(
                    () -> service.embedAll(passages, EmbeddingInputType.PASSAGE)
            );

            List<float[]> vectors = batchFuture.get();
            assertThat(vectors).hasSize(2);
            vectors.forEach(OnnxEmbeddingServiceTest::assertValidVector384);
        }

        assertThat(spyModel.invocations).hasSize(1);
        Invocation invocation = spyModel.invocations.get(0);
        assertThat(invocation.virtualThread()).isFalse();
        assertThat(invocation.threadName()).startsWith("onnx-embedding-");
        assertThat(invocation.inputs()).containsExactly(
                "passage: First section describing authentication headers.",
                "passage: Already prefixed section describing error codes."
        );
    }

    @Test
    void configuredEmbeddingModelBeanRoutesCallsThroughPlatformPool() throws Exception {
        RecordingEmbeddingModel spyModel = new RecordingEmbeddingModel(REAL_MODEL);
        service = new OnnxEmbeddingService(spyModel);
        EmbeddingModel isolatedBean = new EmbeddingConfiguration().embeddingModel(service);

        try (ExecutorService virtualExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<float[]> singleFuture = virtualExecutor.submit(
                    () -> isolatedBean.embed("query: isolated check").content().vector()
            );
            Future<List<Embedding>> batchFuture = virtualExecutor.submit(
                    () -> isolatedBean.embedAll(List.of(TextSegment.from("passage: batch check"))).content()
            );

            assertValidVector384(singleFuture.get());
            List<Embedding> batch = batchFuture.get();
            assertThat(batch).hasSize(1);
            assertValidVector384(batch.get(0).vector());
        }

        assertThat(isolatedBean.dimension()).isEqualTo(384);
        assertThat(spyModel.invocations).hasSize(2);
        assertThat(spyModel.invocations)
                .allSatisfy(inv -> {
                    assertThat(inv.virtualThread()).isFalse();
                    assertThat(inv.threadName()).startsWith("onnx-embedding-");
                });
    }

    private static void assertValidVector384(float[] vector) {
        assertThat(vector).hasSize(384);
        double normSquared = 0.0;
        for (float value : vector) {
            assertThat(Float.isFinite(value)).isTrue();
            normSquared += (double) value * value;
        }
        assertThat(normSquared).isGreaterThan(0.0);
    }

    private record Invocation(boolean virtualThread, String threadName, List<String> inputs) {
    }

    private static final class RecordingEmbeddingModel implements EmbeddingModel {

        private final EmbeddingModel delegate;
        private final List<Invocation> invocations = new CopyOnWriteArrayList<>();

        private RecordingEmbeddingModel(EmbeddingModel delegate) {
            this.delegate = delegate;
        }

        @Override
        public Response<Embedding> embed(String text) {
            Thread current = Thread.currentThread();
            invocations.add(new Invocation(current.isVirtual(), current.getName(), List.of(text)));
            return delegate.embed(text);
        }

        @Override
        public Response<List<Embedding>> embedAll(List<TextSegment> textSegments) {
            Thread current = Thread.currentThread();
            List<String> texts = new ArrayList<>(textSegments.size());
            for (TextSegment segment : textSegments) {
                texts.add(segment.text());
            }
            invocations.add(new Invocation(current.isVirtual(), current.getName(), texts));
            return delegate.embedAll(textSegments);
        }

        @Override
        public int dimension() {
            return delegate.dimension();
        }
    }
}
