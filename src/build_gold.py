"""Проверка двух представлений Gold после загрузки Silver."""

import argparse
import json
from contextlib import closing
from datetime import date, datetime

from db import get_connection


def check_counts(cur, name, silver_sql, gold_sql):
    """Сверяем количество исходных измерений в каждом дне или часе."""
    cur.execute(silver_sql)
    expected = dict(cur.fetchall())

    cur.execute(gold_sql)
    actual = {}
    groups = 0
    for key, measurements, group_count in cur.fetchall():
        actual[key] = int(measurements)
        groups += group_count

    for key in sorted(expected.keys() | actual.keys()):
        if expected.get(key) != actual.get(key):
            raise ValueError(
                f"{name}, {key}: Silver={expected.get(key)}, Gold={actual.get(key)}"
            )

    return {"groups": groups, "measurements": sum(actual.values())}


def check_gold(conn, day=None):
    """Сверяем весь период, включая исправления и удаления в прошлых датах."""
    with conn.cursor() as cur:
        # Дата файла и местная дата измерения могут различаться.
        cur.execute("""
            SELECT count(*), array_agg(DISTINCT local_date ORDER BY local_date)
            FROM silver.network_kpi
            WHERE %s::date IS NULL OR load_date = %s::date
        """, (day, day))
        rows, dates = cur.fetchone()

        daily = check_counts(
            cur, "v_region_daily",
            "SELECT local_date, count(*) FROM silver.network_kpi GROUP BY local_date",
            """SELECT local_date, sum(kpi_rows), count(*)
               FROM gold.v_region_daily GROUP BY local_date""",
        )
        hourly = check_counts(
            cur, "v_hourly_profile",
            "SELECT local_hour, count(*) FROM silver.network_kpi GROUP BY local_hour",
            """SELECT local_hour, sum(kpi_rows), count(*)
               FROM gold.v_hourly_profile GROUP BY local_hour""",
        )

    result = {
        "status": "ok" if rows else "empty",
        "load_date": str(day) if day is not None else None,
        "selected_rows": rows,
        "local_dates": [d.isoformat() for d in dates or []],
        "region_daily": daily,
        "hourly_profile": hourly,
    }
    print(json.dumps(result, ensure_ascii=False))
    return result


def build_day(conn, day):
    """Точка входа для Airflow. VIEW читают Silver без ежедневного REFRESH."""
    if isinstance(day, datetime):
        day = day.date()
    if isinstance(day, str):
        day = date.fromisoformat(day)
    if not isinstance(day, date):
        raise ValueError("Укажи дату загрузки в формате ГГГГ-ММ-ДД")
    return check_gold(conn, day)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сверить Gold с Silver")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--date", type=date.fromisoformat, help="Дата загрузки ГГГГ-ММ-ДД")
    mode.add_argument("--all", action="store_true", help="Все загрузки")
    args = parser.parse_args()
    with closing(get_connection()) as conn:
        if args.all:
            check_gold(conn)
        else:
            build_day(conn, args.date)
