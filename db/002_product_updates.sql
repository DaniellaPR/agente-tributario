-- Actualización para nuevas funciones del producto
-- Ejecutar en Neon después de 001_init.sql

-- Permitir documentos subidos por usuarios (además de fuentes web)
ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS owner_user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS origin TEXT NOT NULL DEFAULT 'source';

ALTER TABLE documents
    ALTER COLUMN source_id DROP NOT NULL;

ALTER TABLE chunks
    ALTER COLUMN source_id DROP NOT NULL;

CREATE INDEX IF NOT EXISTS idx_documents_owner_user_id ON documents(owner_user_id);
CREATE INDEX IF NOT EXISTS idx_documents_origin ON documents(origin);

-- Calendario de obligaciones tributarias
CREATE TABLE IF NOT EXISTS tax_calendar_events (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    due_date DATE NOT NULL,
    period TEXT,
    category TEXT,
    source_name TEXT,
    source_url TEXT,
    region TEXT NOT NULL DEFAULT 'PE',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tax_calendar_events_due_date ON tax_calendar_events(due_date);
CREATE INDEX IF NOT EXISTS idx_tax_calendar_events_active ON tax_calendar_events(is_active);

-- Recordatorios personales
CREATE TABLE IF NOT EXISTS reminders (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    due_date DATE NOT NULL,
    notes TEXT,
    is_done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reminders_user_id ON reminders(user_id);
CREATE INDEX IF NOT EXISTS idx_reminders_due_date ON reminders(due_date);
