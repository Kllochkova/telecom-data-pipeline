-- Таблицы слоя silver

CREATE SCHEMA IF NOT EXISTS silver;

-- Справочник базовых станций
CREATE TABLE IF NOT EXISTS silver.dim_cell (
    cell_id            INTEGER PRIMARY KEY,
    region             TEXT    NOT NULL,
    city               TEXT    NOT NULL,
    technology         TEXT    NOT NULL CHECK (technology IN ('4G', '5G')),
    installation_date  DATE,
    equipment_type     TEXT,
    vendor             TEXT,
    latitude           DOUBLE PRECISION,
    longitude          DOUBLE PRECISION,
    timezone           TEXT    NOT NULL,
    data_source        TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Погода по часам
CREATE TABLE IF NOT EXISTS silver.weather_hourly (
    city               TEXT        NOT NULL,
    measured_at        TIMESTAMPTZ NOT NULL,
    temperature        DOUBLE PRECISION,
    humidity           DOUBLE PRECISION,
    precipitation      DOUBLE PRECISION,
    rain               DOUBLE PRECISION,
    snowfall           DOUBLE PRECISION,
    wind_speed         DOUBLE PRECISION,
    weather_code       INTEGER,
    weather_category   TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (city, measured_at)
);

-- Производственный календарь
CREATE TABLE IF NOT EXISTS silver.calendar (
    date               DATE PRIMARY KEY,
    day_of_week        SMALLINT,
    is_weekend         BOOLEAN,
    is_holiday         BOOLEAN,
    is_workday         BOOLEAN,
    holiday_name       TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Показатели сети по часам
CREATE TABLE IF NOT EXISTS silver.network_kpi (
    cell_id            INTEGER     NOT NULL REFERENCES silver.dim_cell (cell_id),
    measured_at        TIMESTAMPTZ NOT NULL,
    local_date         DATE        NOT NULL,
    local_hour         SMALLINT    NOT NULL,
    users_connected    INTEGER,
    download_speed     DOUBLE PRECISION,
    upload_speed       DOUBLE PRECISION,
    throughput         DOUBLE PRECISION,
    latency            DOUBLE PRECISION,
    packet_loss        DOUBLE PRECISION,
    prb_utilization    DOUBLE PRECISION,
    traffic_volume     DOUBLE PRECISION,
    congestion         BOOLEAN,
    weather_reported   TEXT,
    data_source        TEXT,
    is_late            BOOLEAN     NOT NULL,
    load_date          DATE        NOT NULL,
    raw_id             BIGINT      NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (cell_id, measured_at)
);
CREATE INDEX IF NOT EXISTS ix_silver_kpi_local_date ON silver.network_kpi (local_date);

-- События сети
CREATE TABLE IF NOT EXISTS silver.network_events (
    event_id           BIGINT PRIMARY KEY,
    cell_id            INTEGER     NOT NULL REFERENCES silver.dim_cell (cell_id),
    event_at           TIMESTAMPTZ NOT NULL,
    event_type         TEXT        NOT NULL,
    severity           TEXT,
    description        TEXT,
    resolution_status  TEXT,
    data_source        TEXT,
    is_late            BOOLEAN     NOT NULL,
    load_date          DATE        NOT NULL,
    raw_id             BIGINT      NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_silver_events_cell_time ON silver.network_events (cell_id, event_at);

-- Представление для витрин
CREATE OR REPLACE VIEW silver.v_kpi_enriched AS
SELECT
    k.cell_id,
    k.measured_at,
    k.local_date,
    k.local_hour,
    c.region,
    c.city,
    c.technology,
    c.vendor,
    c.equipment_type,
    k.users_connected,
    k.download_speed,
    k.upload_speed,
    k.throughput,
    k.latency,
    k.packet_loss,
    k.prb_utilization,
    k.traffic_volume,
    k.congestion,
    k.weather_reported,
    w.temperature,
    w.precipitation,
    w.snowfall,
    w.wind_speed,
    w.weather_category,
    cal.is_weekend,
    cal.is_holiday,
    cal.is_workday,
    k.data_source
FROM silver.network_kpi k
JOIN silver.dim_cell c        ON c.cell_id = k.cell_id
LEFT JOIN silver.weather_hourly w
                              ON w.city = c.city AND w.measured_at = k.measured_at
LEFT JOIN silver.calendar cal ON cal.date = k.local_date;
