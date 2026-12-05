package io.statiq.embedding;

import dev.langchain4j.data.embedding.Embedding;
import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.output.Response;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.List;

/**
 * Exposes a platform-thread-isolated {@link EmbeddingModel} bean backed by {@link OnnxEmbeddingService},
 * preventing any caller from invoking ONNX Runtime directly on a Project Loom virtual thread.
 */
@Configuration
public class EmbeddingConfiguration {

    @Bean
    public EmbeddingModel embeddingModel(OnnxEmbeddingService onnxEmbeddingService) {
        return new EmbeddingModel() {
            @Override
            public Response<Embedding> embed(String text) {
                return onnxEmbeddingService.embedRawOnPlatformPool(text);
            }

            @Override
            public Response<List<Embedding>> embedAll(List<TextSegment> textSegments) {
                return onnxEmbeddingService.embedAllRawOnPlatformPool(textSegments);
            }

            @Override
            public int dimension() {
                return onnxEmbeddingService.getDimension();
            }
        };
    }
}
