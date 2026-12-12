"""Data Quality checks for raw.network_kpi.

Run after loading raw data and before raw_to_silver.py.
Failed rows are written to the shared quarantine.records table with dq_ prefix.
"""

import argparse
from pathlib import Path

import pandas as pd

from db import ROOT, fetch_frame, get_connection, insert_rows, to_json

TABLE = "raw.network_kpi"
CHECKS = {
    "dq_latency_required_nonnegative": "latency must be present and >= 0",
    "dq_packet_loss_range": "packet_loss must be between 0 and 100",
    "dq_prb_utilization_range": "prb_utilization must be between 0 and 100",
}


def _numeric(series):
    return pd.to_numeric(series.astype("string").str.strip(), errors="coerce")


def validate_kpi(raw):
    """Return failed check rows as (raw_id, check_name, reason)."""
    issues = []
    if raw.empty:
        return issues

    # Completeness and non-negative latency. Non-numeric strings are handled
    # by the existing raw_to_silver parser (p3_invalid_value), avoiding overlap.
    latency_text = raw["latency"].astype("string").str.strip()
    latency_num = _numeric(raw["latency"])
    missing = latency_text.isna() | latency_text.eq("")
    negative = latency_num.notna() & latency_num.lt(0)

    for row in raw.loc[missing].itertuples(index=False):
        issues.append((int(row.raw_id), "dq_latency_required_nonnegative", "latency is empty"))
    for row in raw.loc[negative].itertuples(index=False):
        issues.append((int(row.raw_id), "dq_latency_required_nonnegative",
                       f"latency={getattr(row, 'latency')}: must be >= 0"))

    # Both measures are percentages and therefore must be in [0, 100].
    for column, check_name in (
        ("packet_loss", "dq_packet_loss_range"),
        ("prb_utilization", "dq_prb_utilization_range"),
    ):
        values = _numeric(raw[column])
        invalid_range = values.notna() & (values.lt(0) | values.gt(100))
        for row in raw.loc[invalid_range].itertuples(index=False):
            value = getattr(row, column)
            issues.append((int(row.raw_id), check_name,
                           f"{column}={value}: expected value between 0 and 100"))

    return issues


def check_day(conn, load_date):
    raw = fetch_frame(
        conn.cursor(),
        f"SELECT * FROM {TABLE} WHERE load_date = %s ORDER BY raw_id",
        (load_date,),
    )
    issues = validate_kpi(raw)

    if issues:
        by_id = raw.set_index("raw_id")
        rows = []
        for raw_id, check_name, reason in issues:
            record = by_id.loc[raw_id]
            rows.append((
                TABLE,
                int(raw_id),
                record["load_date"],
                check_name,
                reason,
                to_json(record.to_dict()),
            ))
        with conn.cursor() as cur:
            insert_rows(
                cur,
                "quarantine.records",
                ["source_table", "raw_id", "load_date", "check_name", "reason", "record"],
                rows,
                "ON CONFLICT (source_table, raw_id, check_name) DO NOTHING",
            )
        conn.commit()

    summary = {name: 0 for name in CHECKS}
    for _, check_name, _ in issues:
        summary[check_name] += 1

    total_failed_rows = len({raw_id for raw_id, _, _ in issues})
    result = {
        "load_date": str(load_date),
        "table": TABLE,
        "rows_checked": len(raw),
        "rows_quarantined": total_failed_rows,
        **summary,
    }
    print("DQ:", result)
    return result


def loaded_days(conn):
    return fetch_frame(
        conn.cursor(),
        f"SELECT DISTINCT load_date FROM {TABLE} ORDER BY load_date",
    )["load_date"].tolist()


def save_report(results):
    if not results:
        return None
    report_dir = ROOT / "reports"
    report_dir.mkdir(exist_ok=True)
    path = report_dir / "data_quality_report.csv"
    pd.DataFrame(results).to_csv(path, index=False, encoding="utf-8-sig")
    print(f"DQ report saved: {path.relative_to(ROOT)}")
    return path


def main():
    parser = argparse.ArgumentParser(description="Run KPI Data Quality checks")
    parser.add_argument("--date", help="Load date, e.g. 2025-01-05")
    parser.add_argument("--all", action="store_true", help="Check all loaded dates")
    args = parser.parse_args()
    if not args.date and not args.all:
        parser.error("specify --date YYYY-MM-DD or --all")

    conn = get_connection()
    try:
        days = [pd.Timestamp(args.date).date()] if args.date else loaded_days(conn)
        results = [check_day(conn, day) for day in days]
        save_report(results)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
