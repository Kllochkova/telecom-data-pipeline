-- Таблицы слоя raw
-- Все колонки хранятся как TEXT

CREATE SCHEMA IF NOT EXISTS raw;

-- KPI сети (загрузка по дням)
CREATE TABLE IF NOT EXISTS raw.network_kpi (
    raw_id             BIGSERIAL PRIMARY KEY,
    load_date          DATE        NOT NULL,
    source_file        TEXT        NOT NULL,
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    "timestamp"        TEXT,
    cell_id            TEXT,
    users_connected    TEXT,
    download_speed     TEXT,
    upload_speed       TEXT,
    latency            TEXT,
    weather            TEXT,
    congestion         TEXT,
    source             TEXT,
    region             TEXT,
    city               TEXT,
    technology         TEXT,
    timezone           TEXT,
    local_hour         TEXT,
    date               TEXT,
    prb_utilization    TEXT,
    traffic_volume     TEXT,
    throughput         TEXT,
    packet_loss        TEXT,
    temperature        TEXT,
    humidity           TEXT,
    precipitation      TEXT,
    rain               TEXT,
    snowfall           TEXT,
    wind_speed         TEXT,
    weather_code       TEXT,
    historical_weather TEXT,
    day_of_week        TEXT,
    is_weekend         TEXT,
    is_holiday         TEXT,
    is_workday         TEXT
);
CREATE INDEX IF NOT EXISTS ix_raw_network_kpi_load_date
    ON raw.network_kpi (load_date);

-- События сети (загрузка по дням)
CREATE TABLE IF NOT EXISTS raw.network_events (
    raw_id             BIGSERIAL PRIMARY KEY,
    load_date          DATE        NOT NULL,
    source_file        TEXT        NOT NULL,
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    event_id           TEXT,
    cell_id            TEXT,
    event_timestamp    TEXT,
    event_type         TEXT,
    severity           TEXT,
    description        TEXT,
    resolution_status  TEXT,
    source             TEXT
);
CREATE INDEX IF NOT EXISTS ix_raw_network_events_load_date
    ON raw.network_events (load_date);

-- Справочник базовых станций
CREATE TABLE IF NOT EXISTS raw.network_infrastructure (
    raw_id             BIGSERIAL PRIMARY KEY,
    load_date          DATE        NOT NULL,
    source_file        TEXT        NOT NULL,
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    cell_id            TEXT,
    region             TEXT,
    city               TEXT,
    technology         TEXT,
    installation_date  TEXT,
    equipment_type     TEXT,
    vendor             TEXT,
    latitude           TEXT,
    longitude          TEXT,
    timezone           TEXT,
    source             TEXT
);

-- Погода
CREATE TABLE IF NOT EXISTS raw.weather_hourly (
    raw_id             BIGSERIAL PRIMARY KEY,
    load_date          DATE        NOT NULL,
    source_file        TEXT        NOT NULL,
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    "timestamp"        TEXT,
    temperature        TEXT,
    humidity           TEXT,
    precipitation      TEXT,
    rain               TEXT,
    snowfall           TEXT,
    wind_speed         TEXT,
    weather_code       TEXT,
    city               TEXT,
    timezone           TEXT
);

-- Производственный календарь
CREATE TABLE IF NOT EXISTS raw.production_calendar (
    raw_id             BIGSERIAL PRIMARY KEY,
    load_date          DATE        NOT NULL,
    source_file        TEXT        NOT NULL,
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    date               TEXT,
    day_of_week        TEXT,
    is_weekend         TEXT,
    is_holiday         TEXT,
    is_workday         TEXT,
    holiday_name       TEXT,
    source             TEXT
);
