-- Записи, не прошедшие проверки

CREATE SCHEMA IF NOT EXISTS quarantine;

CREATE TABLE IF NOT EXISTS quarantine.records (
    quarantine_id  BIGSERIAL PRIMARY KEY,
    source_table   TEXT        NOT NULL,
    raw_id         BIGINT      NOT NULL,
    load_date      DATE        NOT NULL,
    check_name     TEXT        NOT NULL,
    reason         TEXT        NOT NULL,
    record         JSONB,
    detected_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_quarantine_record UNIQUE (source_table, raw_id, check_name)
);

CREATE INDEX IF NOT EXISTS ix_quarantine_load
    ON quarantine.records (source_table, load_date);
