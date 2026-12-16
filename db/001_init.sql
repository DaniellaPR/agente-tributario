-- Estructura inicial de la base de datos
-- Requiere PostgreSQL con extensión pgvector (Neon la soporta)

CREATE EXTENSION IF NOT EXISTS vector;

-- Usuarios (referencia al usuario autenticado)
CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    auth0_sub TEXT NOT NULL UNIQUE,
    email TEXT,
    name TEXT,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_login_at TIMESTAMPTZ
);

-- Fuentes oficiales (links configurables: agregar, quitar, activar/desactivar)
CREATE TABLE IF NOT EXISTS sources (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'web',
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    check_frequency_hours INTEGER NOT NULL DEFAULT 24 CHECK (check_frequency_hours > 0),
    last_checked_at TIMESTAMPTZ,
    last_status TEXT, -- ok / error / pendiente
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT sources_url_unique UNIQUE (url)
);

-- Documentos obtenidos desde las fuentes
CREATE TABLE IF NOT EXISTS documents (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    title TEXT,
    content_type TEXT, -- html / pdf / texto
    content_text TEXT,
    content_hash TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT documents_source_hash_unique UNIQUE (source_id, content_hash)
);

CREATE INDEX IF NOT EXISTS idx_documents_source_id ON documents(source_id);
CREATE INDEX IF NOT EXISTS idx_documents_fetched_at ON documents(fetched_at DESC);
CREATE INDEX IF NOT EXISTS idx_documents_url ON documents(url);

-- Bloques de texto para búsqueda (RAG)
-- embedding: vector para búsqueda semántica (768 por defecto; se puede ajustar según el modelo de embeddings)
CREATE TABLE IF NOT EXISTS chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    source_id BIGINT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    token_count INTEGER,
    embedding VECTOR(768),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chunks_document_index_unique UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_source_id ON chunks(source_id);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING hnsw (embedding vector_cosine_ops);

-- Conversaciones del chat
CREATE TABLE IF NOT EXISTS conversations (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    title TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_updated_at ON conversations(updated_at DESC);

-- Mensajes del chat
CREATE TABLE IF NOT EXISTS messages (
    id BIGSERIAL PRIMARY KEY,
    conversation_id BIGINT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    sources JSONB NOT NULL DEFAULT '[]'::jsonb, -- citas/links usados en la respuesta
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at);

-- Registro de actualizaciones/cargas de fuentes
CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT REFERENCES sources(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'ok', 'error')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    documents_found INTEGER NOT NULL DEFAULT 0,
    documents_saved INTEGER NOT NULL DEFAULT 0,
    chunks_saved INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_source_id ON ingestion_jobs(source_id);
CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_started_at ON ingestion_jobs(started_at DESC);

-- Fuentes iniciales (se pueden desactivar o editar luego)
INSERT INTO sources (name, url, type, description, is_active, check_frequency_hours)
VALUES
    ('SUNAT', 'https://www.sunat.gob.pe/', 'institucional', 'Portal oficial de la SUNAT.', TRUE, 24),
    ('El Peruano', 'https://elperuano.pe/', 'normas', 'Diario oficial El Peruano.', TRUE, 24),
    ('Congreso', 'https://www.congreso.gob.pe/', 'normas', 'Portal del Congreso de la República.', TRUE, 24),
    ('Congreso (gob.pe)', 'https://www.gob.pe/congreso-de-la-republica', 'institucional', 'Página institucional del Congreso en gob.pe.', TRUE, 24),
    ('Tribunal Fiscal (MEF)', 'https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es', 'resoluciones', 'Resoluciones y material del Tribunal Fiscal (MEF).', TRUE, 24),
    ('SBS', 'https://www.sbs.gob.pe/', 'regulacion', 'Superintendencia de Banca, Seguros y AFP.', TRUE, 24)
ON CONFLICT (url) DO NOTHING;
