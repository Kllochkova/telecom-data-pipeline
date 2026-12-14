import argparse

import pandas as pd

from db import (
    fetch_frame,
    frame_to_rows,
    get_connection,
    insert_rows,
    to_json,
    upsert_rows
)


SEVERITY = {"INFO", "WARNING", "MAJOR", "CRITICAL"}
STATUS = {"RESOLVED", "IN_PROGRESS", "OPEN"}
TECHNOLOGY = {"4G": "4G", "LTE": "4G", "5G": "5G", "NR": "5G"}


# 1. ПРИВЕДЕНИЕ ТИПОВ
# Если значение не удалось разобрать, получаем NaN

def parse_int(s):
    num = pd.to_numeric(s, errors="coerce")
    return num.where(num % 1 == 0)


def parse_float(s):
    return pd.to_numeric(s, errors="coerce")


# Время переводится в UTC.
# Время без часового пояса считается UTC.
def parse_timestamp(s):
    return pd.to_datetime(s, errors="coerce", utc=True, format="mixed")


def parse_date(s):
    return pd.to_datetime(s, errors="coerce", format="mixed").dt.date


def parse_bool(s):
    values = {
        "true": True, "t": True, "1": True, "yes": True,
        "false": False, "f": False, "0": False, "no": False
    }
    return s.str.lower().map(values)


def parse_text(s):
    return s


def parse_upper(s):
    return s.str.upper().str.replace(" ", "_", regex=False)


def parse_technology(s):
    return s.str.upper().map(TECHNOLOGY)


def parse_timezone(s):

    def check(tz):
        try:
            pd.Timestamp.now(tz=tz)
            return tz
        except Exception:
            return None

    valid = {tz: check(tz) for tz in s.dropna().unique()}

    return s.map(valid)


PARSERS = {
    "int": parse_int,
    "float": parse_float,
    "timestamp": parse_timestamp,
    "date": parse_date,
    "bool": parse_bool,
    "text": parse_text,
    "upper": parse_upper,
    "technology": parse_technology,
    "timezone": parse_timezone
}


# 2. ОЧИСТКА
# spec: {колонка в silver: (колонка в raw, тип, обязательная)}
# Возвращает очищенные данные и список ошибок

def clean(raw, spec):

    out = pd.DataFrame({
        "raw_id": raw["raw_id"],
        "load_date": raw["load_date"]
    })

    issues = []

    for target, (source, kind, required) in spec.items():

        text = raw[source].astype("string").str.strip()

        blank = (text.isna() | (text == "")).astype(bool)

        values = text.astype(object).where(~blank, None)

        parsed = PARSERS[kind](values)

        invalid = ~blank & pd.isna(parsed)

        for raw_id, value in zip(raw.loc[invalid, "raw_id"], raw.loc[invalid, source]):
            issues.append((raw_id, "p3_invalid_value", f"{source}='{value}': invalid {kind}"))

        if required:
            for raw_id in raw.loc[blank, "raw_id"]:
                issues.append((raw_id, "p3_missing_value", f"{source}: required value is empty"))

        out[target] = parsed

    return out, issues


def check_allowed(df, column, allowed, issues):

    bad = df[column].notna() & ~df[column].isin(allowed)

    for raw_id, value in zip(df.loc[bad, "raw_id"], df.loc[bad, column]):
        issues.append((raw_id, "p3_invalid_value", f"{column}='{value}': not allowed"))


def check_cells(df, cells, issues):

    unknown = df["cell_id"].notna() & ~df["cell_id"].isin(cells["cell_id"])

    for raw_id, cell in zip(df.loc[unknown, "raw_id"], df.loc[unknown, "cell_id"]):
        issues.append((raw_id, "p3_unknown_cell", f"cell_id={int(cell)} not found"))


# 3. QUARANTINE

def write_quarantine(cur, table, raw, issues):

    if not issues:
        return set()

    found = pd.DataFrame(issues, columns=["raw_id", "check_name", "reason"])

    grouped = (
        found.groupby(["raw_id", "check_name"])["reason"]
        .agg("; ".join)
        .reset_index()
    )

    by_id = raw.set_index("raw_id")

    rows = [
        (
            table,
            int(r.raw_id),
            by_id.at[r.raw_id, "load_date"],
            r.check_name,
            r.reason,
            to_json(by_id.loc[r.raw_id].to_dict())
        )
        for r in grouped.itertuples(index=False)
    ]

    insert_rows(
        cur,
        "quarantine.records",
        ["source_table", "raw_id", "load_date", "check_name", "reason", "record"],
        rows,
        "ON CONFLICT (source_table, raw_id, check_name) DO NOTHING"
    )

    return set(found["raw_id"])


# Строки raw, которых нет в quarantine
def read_raw(cur, table, load_date=None):

    sql = f"""
        SELECT r.*
        FROM {table} r
        WHERE NOT EXISTS (
            SELECT 1
            FROM quarantine.records q
            WHERE q.source_table = %s
              AND q.raw_id = r.raw_id
        )
    """

    params = [table]

    if load_date is not None:
        sql += " AND r.load_date = %s"
        params.append(load_date)

    return fetch_frame(cur, sql + " ORDER BY r.raw_id", params)


# Общий порядок обработки: очистка, quarantine, удаление дублей.
# Из дублей остается строка, загруженная последней.
def process(cur, table, raw, spec, key, extra_checks=None):

    stats = {"read": len(raw)}

    if raw.empty:
        stats.update(quarantined=0, duplicates=0)
        return None, stats

    df, issues = clean(raw, spec)

    if extra_checks:
        extra_checks(df, issues)

    bad = write_quarantine(cur, table, raw, issues)

    df = df[~df["raw_id"].isin(bad)]

    before = len(df)

    df = df.sort_values("raw_id").drop_duplicates(key, keep="last")

    stats.update(quarantined=len(bad), duplicates=before - len(df))

    return df, stats


def report(table, stats):

    print(f"{table}: " + ", ".join(f"{k} = {v}" for k, v in stats.items()))


# 4. СПРАВОЧНИКИ

# Коды WMO в категории, как в generate_kpi.py
def classify_weather(code):

    if pd.isna(code):
        return None

    code = int(code)

    if code in [0, 1]:
        return "Clear"

    if code in [2, 3, 45, 48]:
        return "Cloudy"

    if code in [71, 73, 75, 77, 85, 86]:
        return "Snow"

    if code in [95, 96, 99]:
        return "Storm"

    if code in [51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82]:
        return "Rain"

    return "Other"


CELL_SPEC = {
    "cell_id": ("cell_id", "int", True),
    "region": ("region", "text", True),
    "city": ("city", "text", True),
    "technology": ("technology", "technology", True),
    "installation_date": ("installation_date", "date", False),
    "equipment_type": ("equipment_type", "text", False),
    "vendor": ("vendor", "text", False),
    "latitude": ("latitude", "float", False),
    "longitude": ("longitude", "float", False),
    "timezone": ("timezone", "timezone", True),
    "data_source": ("source", "text", False)
}

WEATHER_SPEC = {
    "city": ("city", "text", True),
    "measured_at": ("timestamp", "timestamp", True),
    "temperature": ("temperature", "float", False),
    "humidity": ("humidity", "float", False),
    "precipitation": ("precipitation", "float", False),
    "rain": ("rain", "float", False),
    "snowfall": ("snowfall", "float", False),
    "wind_speed": ("wind_speed", "float", False),
    "weather_code": ("weather_code", "int", False)
}

CALENDAR_SPEC = {
    "date": ("date", "date", True),
    "day_of_week": ("day_of_week", "int", False),
    "is_weekend": ("is_weekend", "bool", False),
    "is_holiday": ("is_holiday", "bool", False),
    "is_workday": ("is_workday", "bool", False),
    "holiday_name": ("holiday_name", "text", False)
}


def build_reference(conn):

    result = {}

    with conn.cursor() as cur:

        # Справочник базовых станций
        raw = read_raw(cur, "raw.network_infrastructure")
        df, stats = process(cur, "raw.network_infrastructure", raw, CELL_SPEC, ["cell_id"])

        if df is not None:
            columns = list(CELL_SPEC)
            upsert_rows(cur, "silver.dim_cell", columns, ["cell_id"], frame_to_rows(df, columns))
            stats["written"] = len(df)

        result["silver.dim_cell"] = stats
        report("silver.dim_cell", stats)

        # Погода
        raw = read_raw(cur, "raw.weather_hourly")
        df, stats = process(cur, "raw.weather_hourly", raw, WEATHER_SPEC, ["city", "measured_at"])

        if df is not None:
            df["weather_category"] = df["weather_code"].map(classify_weather)
            columns = list(WEATHER_SPEC) + ["weather_category"]
            upsert_rows(cur, "silver.weather_hourly", columns, ["city", "measured_at"], frame_to_rows(df, columns))
            stats["written"] = len(df)

        result["silver.weather_hourly"] = stats
        report("silver.weather_hourly", stats)

        # Календарь
        raw = read_raw(cur, "raw.production_calendar")
        df, stats = process(cur, "raw.production_calendar", raw, CALENDAR_SPEC, ["date"])

        if df is not None:
            columns = list(CALENDAR_SPEC)
            upsert_rows(cur, "silver.calendar", columns, ["date"], frame_to_rows(df, columns))
            stats["written"] = len(df)

        result["silver.calendar"] = stats
        report("silver.calendar", stats)

    conn.commit()

    return result


# 5. KPI И СОБЫТИЯ ЗА ДЕНЬ

KPI_SPEC = {
    "cell_id": ("cell_id", "int", True),
    "measured_at": ("timestamp", "timestamp", True),
    "users_connected": ("users_connected", "int", False),
    "download_speed": ("download_speed", "float", False),
    "upload_speed": ("upload_speed", "float", False),
    "throughput": ("throughput", "float", False),
    "latency": ("latency", "float", False),
    "packet_loss": ("packet_loss", "float", False),
    "prb_utilization": ("prb_utilization", "float", False),
    "traffic_volume": ("traffic_volume", "float", False),
    "congestion": ("congestion", "bool", False),
    "weather_reported": ("weather", "text", False),
    "data_source": ("source", "text", False),
    "file_region": ("region", "text", False),
    "file_technology": ("technology", "technology", False)
}

KPI_COLUMNS = [
    "cell_id", "measured_at", "local_date", "local_hour",
    "users_connected", "download_speed", "upload_speed", "throughput",
    "latency", "packet_loss", "prb_utilization", "traffic_volume",
    "congestion", "weather_reported", "data_source", "is_late",
    "load_date", "raw_id"
]

EVENT_SPEC = {
    "event_id": ("event_id", "int", True),
    "cell_id": ("cell_id", "int", True),
    "event_at": ("event_timestamp", "timestamp", True),
    "event_type": ("event_type", "upper", True),
    "severity": ("severity", "upper", False),
    "description": ("description", "text", False),
    "resolution_status": ("resolution_status", "upper", False),
    "data_source": ("source", "text", False)
}


def build_day(conn, day):

    day = pd.Timestamp(day).date()

    result = {}

    with conn.cursor() as cur:

        cells = fetch_frame(
            cur,
            "SELECT cell_id, region, technology, timezone FROM silver.dim_cell"
        )

        if cells.empty:
            raise RuntimeError("silver.dim_cell is empty, run build_reference first")

            # Проверяем наличие исходных данных за дату загрузки
        for table in ("raw.network_kpi", "raw.network_events"):
            cur.execute(
                f"SELECT EXISTS (SELECT 1 FROM {table} WHERE load_date = %s)",
                (day,)
            )

            if not cur.fetchone()[0]:
                raise RuntimeError(f"No raw data in {table} for {day}")

            # Удаляем результаты предыдущей обработки даты.
            # Удаление и последующая загрузка выполняются в одной транзакции.
        for table in ("silver.network_kpi", "silver.network_events"):
            cur.execute(
                f"DELETE FROM {table} WHERE load_date = %s",
                (day,)
            )

            # KPI
        raw = read_raw(cur, "raw.network_kpi", day)

        df, stats = process(
            cur, "raw.network_kpi", raw, KPI_SPEC, ["cell_id", "measured_at"],
            extra_checks=lambda d, i: check_cells(d, cells, i)
        )

        if df is not None:

            df = df.merge(
                cells.rename(columns={
                    "region": "cell_region",
                    "technology": "cell_technology"
                }),
                on="cell_id",
                how="left"
            )

            # Регион и технология берутся из справочника.
            # Считаем расхождения с файлом KPI.
            stats["region_mismatch"] = int((
                df["file_region"].notna()
                & (df["file_region"] != df["cell_region"])
            ).sum())

            stats["technology_mismatch"] = int((
                df["file_technology"].notna()
                & (df["file_technology"] != df["cell_technology"])
            ).sum())

            # Местные дата и час по часовому поясу станции
            for timezone, index in df.groupby("timezone").groups.items():
                local_time = df.loc[index, "measured_at"].dt.tz_convert(timezone)
                df.loc[index, "local_date"] = local_time.dt.date
                df.loc[index, "local_hour"] = local_time.dt.hour

            # Запоздавшие записи
            df["is_late"] = df["measured_at"].dt.date < day
            stats["late"] = int(df["is_late"].sum())

            # Старая загрузка не перезаписывает новую
            upsert_rows(
                cur, "silver.network_kpi", KPI_COLUMNS, ["cell_id", "measured_at"],
                frame_to_rows(df, KPI_COLUMNS),
                only_if="t.load_date <= EXCLUDED.load_date"
            )

            stats["written"] = len(df)

        result["silver.network_kpi"] = stats
        report("silver.network_kpi", stats)

        # События
        def event_checks(d, issues):
            check_cells(d, cells, issues)
            check_allowed(d, "severity", SEVERITY, issues)
            check_allowed(d, "resolution_status", STATUS, issues)

        raw = read_raw(cur, "raw.network_events", day)

        df, stats = process(
            cur, "raw.network_events", raw, EVENT_SPEC, ["event_id"],
            extra_checks=event_checks
        )

        if df is not None:

            df["is_late"] = df["event_at"].dt.date < day
            stats["late"] = int(df["is_late"].sum())

            columns = list(EVENT_SPEC) + ["is_late", "load_date", "raw_id"]

            upsert_rows(
                cur, "silver.network_events", columns, ["event_id"],
                frame_to_rows(df, columns),
                only_if="t.load_date <= EXCLUDED.load_date"
            )

            stats["written"] = len(df)

        result["silver.network_events"] = stats
        report("silver.network_events", stats)

    conn.commit()

    return result


def loaded_days(conn):

    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT load_date FROM raw.network_kpi ORDER BY 1")
        return [row[0] for row in cur.fetchall()]


# 6. ЗАПУСК ИЗ ТЕРМИНАЛА
# python src/raw_to_silver.py --reference
# python src/raw_to_silver.py --date 2025-01-05
# python src/raw_to_silver.py --all

if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--date")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    conn = get_connection()

    try:
        if args.reference:
            build_reference(conn)

        if args.date:
            build_day(conn, args.date)

        if args.all:
            for day in loaded_days(conn):
                print("\n" + str(day))
                build_day(conn, day)

    finally:
        conn.close()
