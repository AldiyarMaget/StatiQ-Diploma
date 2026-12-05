CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS statiq_embeddings (
    id UUID PRIMARY KEY,
    source_file VARCHAR(255) NOT NULL,
    doc_type VARCHAR(50) NOT NULL,
    section_path TEXT,
    content TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(384) NOT NULL,
    tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('simple', coalesce(section_path, '') || ' ' || content)
    ) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_statiq_embeddings_embedding_hnsw
    ON statiq_embeddings USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_statiq_embeddings_tsv_gin
    ON statiq_embeddings USING gin (tsv);

CREATE INDEX IF NOT EXISTS idx_statiq_embeddings_source_file
    ON statiq_embeddings (source_file);

CREATE INDEX IF NOT EXISTS idx_statiq_embeddings_doc_type
    ON statiq_embeddings (doc_type);
