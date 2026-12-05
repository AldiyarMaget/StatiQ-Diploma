package io.statiq.embedding;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Configuration properties for the in-process ONNX embedding runtime.
 */
@ConfigurationProperties(prefix = "statiq.embedding")
public class EmbeddingProperties {

    private String modelName = "e5-small-v2-q";
    private int dimension = 384;
    private String queryPrefix = "query: ";
    private String passagePrefix = "passage: ";
    private int poolSize = 0;

    public String getModelName() {
        return modelName;
    }

    public void setModelName(String modelName) {
        this.modelName = modelName;
    }

    public int getDimension() {
        return dimension;
    }

    public void setDimension(int dimension) {
        this.dimension = dimension;
    }

    public String getQueryPrefix() {
        return queryPrefix;
    }

    public void setQueryPrefix(String queryPrefix) {
        this.queryPrefix = queryPrefix;
    }

    public String getPassagePrefix() {
        return passagePrefix;
    }

    public void setPassagePrefix(String passagePrefix) {
        this.passagePrefix = passagePrefix;
    }

    public int getPoolSize() {
        return poolSize;
    }

    public void setPoolSize(int poolSize) {
        this.poolSize = poolSize;
    }
}
