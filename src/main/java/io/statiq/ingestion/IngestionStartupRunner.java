package io.statiq.ingestion;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

/**
 * Triggers idempotent corpus ingestion on application startup when {@code statiq.ingestion.on-startup=true}.
 */
@Component
public class IngestionStartupRunner implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(IngestionStartupRunner.class);

    private final IngestionProperties properties;
    private final IngestionService ingestionService;

    public IngestionStartupRunner(IngestionProperties properties, IngestionService ingestionService) {
        this.properties = properties;
        this.ingestionService = ingestionService;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        if (!properties.isOnStartup()) {
            log.info("Startup document ingestion is disabled (statiq.ingestion.on-startup=false).");
            return;
        }
        IngestionService.IngestionSummary summary = ingestionService.ingestConfiguredDirectory();
        log.info("Startup ingestion finished: {} documents, {} segments indexed.",
                summary.documentsLoaded(), summary.segmentsIndexed());
    }
}
