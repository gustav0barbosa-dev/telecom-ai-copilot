-- Pode ser executado várias vezes sem efeito colateral.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Busca textual em português que ignora acentos ("conexao" encontra "conexão").
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_ts_config WHERE cfgname = 'pt_busca') THEN
        CREATE TEXT SEARCH CONFIGURATION pt_busca (COPY = portuguese);
        ALTER TEXT SEARCH CONFIGURATION pt_busca
            ALTER MAPPING FOR hword, hword_part, word WITH unaccent, portuguese_stem;
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('atendente', 'admin')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversations (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_conversations_user ON conversations (user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seq             BIGINT GENERATED ALWAYS AS IDENTITY,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT NOT NULL,
    payload         JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_messages_conversation ON messages (conversation_id, seq);

CREATE TABLE IF NOT EXISTS documents (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title        TEXT NOT NULL,
    source       TEXT NOT NULL,
    content_hash TEXT NOT NULL UNIQUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 384 é a dimensão do modelo de embeddings padrão.
-- Ao trocar por um modelo de outra dimensão, altere aqui e recrie a tabela.
CREATE TABLE IF NOT EXISTS document_chunks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id     UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    position        INT NOT NULL,
    section         TEXT NOT NULL,
    content         TEXT NOT NULL,
    embedding       VECTOR(384) NOT NULL,
    embedding_model TEXT NOT NULL,
    tsv TSVECTOR GENERATED ALWAYS AS (
        setweight(to_tsvector('pt_busca', section), 'A') ||
        setweight(to_tsvector('pt_busca', content), 'B')
    ) STORED,
    UNIQUE (document_id, position)
);
CREATE INDEX IF NOT EXISTS ix_chunks_embedding
    ON document_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS ix_chunks_tsv ON document_chunks USING gin (tsv);

CREATE TABLE IF NOT EXISTS feedback (
    message_id UUID PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
    user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    useful     BOOLEAN NOT NULL,
    comment    TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Métricas técnicas. Não guarda o texto das mensagens.
CREATE TABLE IF NOT EXISTS ai_logs (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id        UUID REFERENCES users(id) ON DELETE SET NULL,
    category       TEXT NOT NULL,
    status         TEXT NOT NULL,
    generator      TEXT NOT NULL,
    top_similarity REAL,
    retrieval_ms   INT NOT NULL,
    generation_ms  INT NOT NULL,
    total_ms       INT NOT NULL,
    tokens_input   INT NOT NULL DEFAULT 0,
    tokens_output  INT NOT NULL DEFAULT 0,
    cost           NUMERIC(12, 6) NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_ai_logs_user ON ai_logs (user_id, created_at DESC);
