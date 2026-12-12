from pathlib import Path
from datetime import date
import argparse
import json

import pandas as pd

from db import ROOT, get_connection, init_db, insert_rows


DATA = ROOT / "data"
DAILY = DATA / "daily"


# 1. ОЖИДАЕМЫЕ КОЛОНКИ

KPI_COLUMNS = [
    "timestamp", "cell_id", "users_connected", "download_speed",
    "upload_speed", "latency", "weather", "congestion", "source",
    "region", "city", "technology", "timezone", "local_hour", "date",
    "prb_utilization", "traffic_volume", "throughput", "packet_loss",
    "temperature", "humidity", "precipitation", "rain", "snowfall",
    "wind_speed", "weather_code", "historical_weather", "day_of_week",
    "is_weekend", "is_holiday", "is_workday"
]

EVENT_COLUMNS = [
    "event_id", "cell_id", "event_timestamp", "event_type",
    "severity", "description", "resolution_status", "source"
]

INFRA_COLUMNS = [
    "cell_id", "region", "city", "technology", "installation_date",
    "equipment_type", "vendor", "latitude", "longitude", "timezone",
    "source"
]

WEATHER_COLUMNS = [
    "timestamp", "temperature", "humidity", "precipitation", "rain",
    "snowfall", "wind_speed", "weather_code", "city", "timezone"
]

CALENDAR_COLUMNS = [
    "date", "day_of_week", "is_weekend", "is_holiday", "is_workday",
    "holiday_name", "source"
]

# Справочники загружаются полностью
REFERENCES = {
    "raw.network_infrastructure": (
        [
            DAILY / "network_infrastructure.csv",
            DATA / "synthetic/network_infrastructure.csv"
        ],
        INFRA_COLUMNS
    ),
    "raw.weather_hourly": (
        [DATA / "external/weather/historical_weather.csv"],
        WEATHER_COLUMNS
    ),
    "raw.production_calendar": (
        [DATA / "external/holidays/production_calendar.csv"],
        CALENDAR_COLUMNS
    )
}


# 2. ЧТЕНИЕ ФАЙЛОВ
# Все значения читаются как текст

def read_csv(path):

    df = pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig"
    )

    return df.replace({"": None})


def read_json(path):

    records = json.loads(path.read_text(encoding="utf-8"))

    df = pd.DataFrame(records)

    return df.apply(
        lambda col: col.map(lambda v: None if v is None else str(v))
    )


# Проверка схемы файла
def check_schema(df, columns, path):

    missing = [c for c in columns if c not in df.columns]

    if missing:
        raise ValueError(f"{path.name}: missing columns {missing}")

    extra = [c for c in df.columns if c not in columns]

    if extra:
        print(f"Warning: {path.name}: extra columns skipped {extra}")

    return df[columns]


def write(cur, table, df, columns, load_date, source_file):

    rows = [
        (load_date, source_file, *[None if pd.isna(v) else v for v in row])
        for row in df[columns].itertuples(index=False)
    ]

    insert_rows(cur, table, ["load_date", "source_file", *columns], rows)

    return len(rows)


# 3. ЗАГРУЗКА ЗА ДЕНЬ
# Перед вставкой удаляются строки за этот же день,
# поэтому повторный запуск не создает дублей

def load_day(conn, day):

    day = pd.Timestamp(day).date()

    folder = DAILY / day.isoformat()

    if not folder.exists():
        raise FileNotFoundError(f"Folder not found: {folder}")

    files = [
        ("raw.network_kpi", folder / "network_kpi.csv", read_csv, KPI_COLUMNS),
        ("raw.network_events", folder / "network_events.json", read_json, EVENT_COLUMNS)
    ]

    stats = {}

    with conn.cursor() as cur:

        for table, path, reader, columns in files:

            df = check_schema(reader(path), columns, path)

            cur.execute(
                "DELETE FROM quarantine.records "
                "WHERE source_table = %s AND load_date = %s",
                (table, day)
            )

            cur.execute(f"DELETE FROM {table} WHERE load_date = %s", (day,))

            deleted = cur.rowcount

            stats[table] = write(
                cur, table, df, columns, day,
                str(path.relative_to(ROOT))
            )

            print(f"{table}: {stats[table]} rows (replaced: {deleted})")

    conn.commit()

    return stats


# 4. ЗАГРУЗКА СПРАВОЧНИКОВ

def load_reference(conn, run_date=None):

    run_date = pd.Timestamp(run_date).date() if run_date else date.today()

    stats = {}

    with conn.cursor() as cur:

        for table, (paths, columns) in REFERENCES.items():

            path = next((p for p in paths if p.exists()), None)

            if path is None:
                raise FileNotFoundError(f"File not found for {table}")

            df = check_schema(read_csv(path), columns, path)

            cur.execute(
                "DELETE FROM quarantine.records WHERE source_table = %s",
                (table,)
            )

            cur.execute(f"DELETE FROM {table}")

            stats[table] = write(
                cur, table, df, columns, run_date,
                str(path.relative_to(ROOT))
            )

            print(f"{table}: {stats[table]} rows")

    conn.commit()

    return stats


def all_days():

    return sorted(p.name for p in DAILY.iterdir() if p.is_dir())


# 5. ЗАПУСК ИЗ ТЕРМИНАЛА
# python src/load_raw.py --init
# python src/load_raw.py --reference
# python src/load_raw.py --date 2025-01-05
# python src/load_raw.py --all

if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--date")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    conn = get_connection()

    try:
        if args.init:
            init_db(conn)

        if args.reference:
            load_reference(conn)

        if args.date:
            load_day(conn, args.date)

        if args.all:
            for day in all_days():
                print("\n" + day)
                load_day(conn, day)

    finally:
        conn.close()
