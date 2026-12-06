package io.statiq.llm;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.context.config.ConfigDataEnvironmentPostProcessor;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.core.env.StandardEnvironment;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.assertj.core.api.Assertions.assertThat;

class LlmConfigBindingTest {

    @TempDir
    Path tempDir;

    @Test
    void bindsGeminiPropertiesFromDotEnvViaConfigDataImport() throws Exception {
        Path envFile = tempDir.resolve("test.env");
        Files.writeString(envFile, """
                GEMINI_API_KEY=test-synthetic-gemini-key-123456
                GEMINI_MODEL=gemini-3.5-flash-lite
                ANTHROPIC_API_KEY=your-anthropic-api-key-here
                """, StandardCharsets.UTF_8);

        StandardEnvironment environment = new StandardEnvironment();
        environment.getPropertySources().addFirst(new org.springframework.core.env.MapPropertySource(
                "testConfigLocation",
                java.util.Map.of("spring.config.import", "optional:file:" + envFile.toAbsolutePath() + "[.properties]")
        ));

        ConfigDataEnvironmentPostProcessor.applyTo(environment);

        LlmProperties bound = Binder.get(environment)
                .bind("statiq.llm", LlmProperties.class)
                .get();

        assertThat(bound.getGemini().getApiKey()).isEqualTo("test-synthetic-gemini-key-123456");
        assertThat(bound.getGemini().getModel()).isEqualTo("gemini-3.5-flash-lite");

        GeminiLlmClient geminiClient = new GeminiLlmClient(bound);
        assertThat(geminiClient.isAvailable()).isTrue();

        AnthropicFallbackLlmClient anthropicClient = new AnthropicFallbackLlmClient(bound);
        assertThat(anthropicClient.isAvailable()).isFalse();
    }

    @Test
    void handlesQuotedApiKeyAndRejectsBlankOrPlaceholderKeys() {
        LlmProperties quotedProps = new LlmProperties();
        quotedProps.getGemini().setApiKey("  \"test-quoted-gemini-key\"  ");
        assertThat(new GeminiLlmClient(quotedProps).isAvailable()).isTrue();

        LlmProperties placeholderProps = new LlmProperties();
        placeholderProps.getGemini().setApiKey("your-gemini-api-key-here");
        assertThat(new GeminiLlmClient(placeholderProps).isAvailable()).isFalse();

        LlmProperties blankProps = new LlmProperties();
        blankProps.getGemini().setApiKey("   ");
        assertThat(new GeminiLlmClient(blankProps).isAvailable()).isFalse();
    }
}
