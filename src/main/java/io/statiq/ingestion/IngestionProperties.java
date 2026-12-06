package io.statiq.ingestion;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Configuration properties for the document ingestion pipeline.
 */
@ConfigurationProperties(prefix = "statiq.ingestion")
public class IngestionProperties {

    private boolean onStartup = true;
    private String documentsPath = "./documents";
    private int batchSize = 32;
    private int maxChunkTokens = 450;
    private int windowTokens = 400;
    private int overlapTokens = 50;
    private int maxSchemaDepth = 10;

    public boolean isOnStartup() {
        return onStartup;
    }

    public void setOnStartup(boolean onStartup) {
        this.onStartup = onStartup;
    }

    public String getDocumentsPath() {
        return documentsPath;
    }

    public void setDocumentsPath(String documentsPath) {
        this.documentsPath = documentsPath;
    }

    public int getBatchSize() {
        return batchSize;
    }

    public void setBatchSize(int batchSize) {
        this.batchSize = batchSize;
    }

    public int getMaxChunkTokens() {
        return maxChunkTokens;
    }

    public void setMaxChunkTokens(int maxChunkTokens) {
        this.maxChunkTokens = maxChunkTokens;
    }

    public int getWindowTokens() {
        return windowTokens;
    }

    public void setWindowTokens(int windowTokens) {
        this.windowTokens = windowTokens;
    }

    public int getOverlapTokens() {
        return overlapTokens;
    }

    public void setOverlapTokens(int overlapTokens) {
        this.overlapTokens = overlapTokens;
    }

    public int getMaxSchemaDepth() {
        return maxSchemaDepth;
    }

    public void setMaxSchemaDepth(int maxSchemaDepth) {
        this.maxSchemaDepth = maxSchemaDepth;
    }
}
