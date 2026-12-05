package io.statiq;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

/**
 * Entry point for the StatIQ Core knowledge discovery engine.
 */
@SpringBootApplication
@ConfigurationPropertiesScan
public class StatiqApplication {

    public static void main(String[] args) {
        SpringApplication.run(StatiqApplication.class, args);
    }
}
