from pathlib import Path
from datetime import date, datetime
import json
import math
import os

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"

SQL_FILES = [
    "01_create_schemas.sql",
    "02_raw_tables.sql",
    "03_quarantine.sql",
    "04_silver_tables.sql"
]


# Параметры подключения из файла .env
def read_env():

    path = ROOT / ".env"

    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():

        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)

        os.environ.setdefault(key.strip(), value.strip())


# Подключение для запуска из терминала.
# В Airflow используется PostgresHook.
def get_connection():

    import psycopg2

    read_env()

    return psycopg2.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=os.getenv("PGPORT", "5432"),
        dbname=os.getenv("PGDATABASE", "telecom_db"),
        user=os.getenv("PGUSER", "telecom_user"),
        password=os.getenv("PGPASSWORD")
    )


# Создание схем и таблиц
def init_db(conn):

    with conn.cursor() as cur:

        for name in SQL_FILES:

            cur.execute((SQL / name).read_text(encoding="utf-8"))

            print("Executed:", name)

    conn.commit()


# NaN, NaT и типы numpy в обычные значения Python
def to_db_value(value):

    if value is None or value is pd.NaT:
        return None

    if isinstance(value, float) and math.isnan(value):
        return None

    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    if isinstance(value, np.generic):
        return value.item()

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return value


def frame_to_rows(df, columns):

    return [
        tuple(to_db_value(v) for v in row)
        for row in df[columns].itertuples(index=False)
    ]


# Вставка строк пачками
def insert_rows(cur, table, columns, rows, suffix=""):

    if not rows:
        return

    names = ", ".join(f'"{c}"' for c in columns)

    sql = f"INSERT INTO {table} ({names}) VALUES %s {suffix}"

    try:
        from psycopg2.extras import execute_values
        execute_values(cur, sql, rows, page_size=1000)

    except ImportError:
        placeholders = ", ".join(["%s"] * len(columns))
        cur.executemany(sql.replace("%s", f"({placeholders})", 1), rows)


# Вставка с обновлением существующих строк.
# t - строка в таблице, EXCLUDED - новая строка.
def upsert_rows(cur, table, columns, key, rows, only_if=None):

    updates = ", ".join(
        f'"{c}" = EXCLUDED."{c}"'
        for c in columns
        if c not in key
    )

    keys = ", ".join(f'"{c}"' for c in key)

    suffix = (
        f"ON CONFLICT ({keys}) DO UPDATE "
        f"SET {updates}, updated_at = now()"
    )

    if only_if:
        suffix += f" WHERE {only_if}"

    insert_rows(cur, f"{table} AS t", columns, rows, suffix)


def fetch_frame(cur, sql, params=None):

    cur.execute(sql, params)

    columns = [d[0] for d in cur.description]

    return pd.DataFrame(cur.fetchall(), columns=columns)


def to_json(record):

    def default(value):
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        return str(value)

    return json.dumps(
        {k: to_db_value(v) for k, v in record.items()},
        ensure_ascii=False,
        default=default
    )
