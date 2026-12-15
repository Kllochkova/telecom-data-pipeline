-- Инициализация после sql/04_silver_tables.sql. Обе витрины читают текущую Silver.
-- kpi_rows учитывает все строки. Для каждой метрики *_samples считает известные значения.
-- Доля перегрузок считается среди измерений с заполненным признаком congestion.
CREATE SCHEMA IF NOT EXISTS gold;

-- День (местная дата), регион, технология.
CREATE OR REPLACE VIEW gold.v_region_daily AS
SELECT
    local_date,
    region,
    technology,
    COUNT(*) AS kpi_rows,
    COUNT(DISTINCT cell_id) AS observed_cells,
    COUNT(users_connected) AS users_samples,
    AVG(users_connected) AS avg_users_connected,
    COUNT(download_speed) AS download_samples,
    AVG(download_speed) AS avg_download_speed,
    COUNT(upload_speed) AS upload_samples,
    AVG(upload_speed) AS avg_upload_speed,
    COUNT(latency) AS latency_samples,
    AVG(latency) AS avg_latency,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY latency) AS p95_latency,
    COUNT(packet_loss) AS packet_loss_samples,
    AVG(packet_loss) AS avg_packet_loss_pct,
    COUNT(prb_utilization) AS prb_samples,
    AVG(prb_utilization) AS avg_prb_utilization_pct,
    COUNT(traffic_volume) AS traffic_samples,
    SUM(traffic_volume) AS total_traffic_volume,
    COUNT(congestion) AS congestion_samples,
    COUNT(*) FILTER (WHERE congestion IS TRUE) AS congested_rows,
    100.0 * COUNT(*) FILTER (WHERE congestion IS TRUE) / NULLIF(COUNT(congestion), 0) AS congestion_pct,
    COUNT(weather_category) AS weather_samples,
    COUNT(is_workday) AS calendar_samples
FROM silver.v_kpi_enriched
GROUP BY local_date, region, technology;
COMMENT ON VIEW gold.v_region_daily IS 'День (местная дата), регион, технология.';

-- Местный час, тип дня, регион, технология. Весь загруженный период.
CREATE OR REPLACE VIEW gold.v_hourly_profile AS
WITH base AS (
    SELECT *,
        CASE
            WHEN is_workday IS TRUE THEN 'workday'
            WHEN is_holiday IS TRUE THEN 'holiday'
            WHEN is_weekend IS TRUE THEN 'weekend'
            WHEN is_workday IS FALSE THEN 'other_nonworkday'
            ELSE 'unknown'
        END AS day_type
    FROM silver.v_kpi_enriched
)
SELECT
    region,
    technology,
    local_hour,
    day_type,
    COUNT(*) AS kpi_rows,
    COUNT(DISTINCT cell_id) AS observed_cells,
    COUNT(users_connected) AS users_samples,
    AVG(users_connected) AS avg_users_connected,
    COUNT(download_speed) AS download_samples,
    AVG(download_speed) AS avg_download_speed,
    COUNT(upload_speed) AS upload_samples,
    AVG(upload_speed) AS avg_upload_speed,
    COUNT(latency) AS latency_samples,
    AVG(latency) AS avg_latency,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY latency) AS p95_latency,
    COUNT(packet_loss) AS packet_loss_samples,
    AVG(packet_loss) AS avg_packet_loss_pct,
    COUNT(prb_utilization) AS prb_samples,
    AVG(prb_utilization) AS avg_prb_utilization_pct,
    COUNT(traffic_volume) AS traffic_samples,
    SUM(traffic_volume) AS total_traffic_volume,
    COUNT(congestion) AS congestion_samples,
    COUNT(*) FILTER (WHERE congestion IS TRUE) AS congested_rows,
    100.0 * COUNT(*) FILTER (WHERE congestion IS TRUE) / NULLIF(COUNT(congestion), 0) AS congestion_pct,
    COUNT(weather_category) AS weather_samples,
    COUNT(is_workday) AS calendar_samples
FROM base
GROUP BY region, technology, local_hour, day_type;
COMMENT ON VIEW gold.v_hourly_profile IS 'Местный час, тип дня, регион, технология. Весь загруженный период.';
