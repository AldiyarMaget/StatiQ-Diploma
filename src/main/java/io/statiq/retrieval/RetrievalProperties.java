package io.statiq.retrieval;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Configuration parameters for hybrid sparse-dense retrieval, RRF fusion, and domain re-scoring.
 */
@ConfigurationProperties(prefix = "statiq.retrieval")
public class RetrievalProperties {

    private int candidateLimit = 20;
    private int topK = 6;
    private int rrfK = 60;
    private double swaggerPenaltyMultiplier = 0.45;
    private double swaggerBoostMultiplier = 1.25;
    private double rbacBoostMultiplier = 1.15;
    private double minDenseSimilarity = 0.65;

    public int getCandidateLimit() {
        return candidateLimit;
    }

    public void setCandidateLimit(int candidateLimit) {
        this.candidateLimit = candidateLimit;
    }

    public int getTopK() {
        return topK;
    }

    public void setTopK(int topK) {
        this.topK = topK;
    }

    public int getRrfK() {
        return rrfK;
    }

    public void setRrfK(int rrfK) {
        this.rrfK = rrfK;
    }

    public double getSwaggerPenaltyMultiplier() {
        return swaggerPenaltyMultiplier;
    }

    public void setSwaggerPenaltyMultiplier(double swaggerPenaltyMultiplier) {
        this.swaggerPenaltyMultiplier = swaggerPenaltyMultiplier;
    }

    public double getSwaggerBoostMultiplier() {
        return swaggerBoostMultiplier;
    }

    public void setSwaggerBoostMultiplier(double swaggerBoostMultiplier) {
        this.swaggerBoostMultiplier = swaggerBoostMultiplier;
    }

    public double getRbacBoostMultiplier() {
        return rbacBoostMultiplier;
    }

    public void setRbacBoostMultiplier(double rbacBoostMultiplier) {
        this.rbacBoostMultiplier = rbacBoostMultiplier;
    }

    public double getMinDenseSimilarity() {
        return minDenseSimilarity;
    }

    public void setMinDenseSimilarity(double minDenseSimilarity) {
        this.minDenseSimilarity = minDenseSimilarity;
    }
}
