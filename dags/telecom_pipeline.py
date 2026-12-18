
import sys
from contextlib import closing
from datetime import timedelta
from pathlib import Path

import pendulum

from airflow.sdk import dag, task, get_current_context, Param
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.timetables.interval import CronDataIntervalTimetable


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def get_connection(conn_id):
    return PostgresHook(
        postgres_conn_id=conn_id
    ).get_conn()


@dag(
    dag_id="telecom_pipeline",
    description="Обработка телекоммуникационных данных",
    start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
    end_date=pendulum.datetime(2025, 1, 31, tz="UTC"),
    schedule=CronDataIntervalTimetable(
        "0 0 * * *",
        timezone="UTC"
    ),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "telecom_team",
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
    },
    params={
        "load_date": Param(
            None,
            type=["null", "string"],
            format="date"
        ),
        "postgres_conn_id": Param(
            "telecom_postgres",
            enum=[
                "telecom_postgres",
                "telecom_postgres_test"
            ]
        ),
    },
    tags=["telecom", "etl", "data-quality"],
)
def telecom_pipeline():

    @task
    def check_source_files():
        context = get_current_context()
        params = context["params"]

        load_date = params["load_date"]

        if not load_date:
            interval = context.get("data_interval_start")

            if interval is None:
                raise ValueError("Specify load_date")

            load_date = interval.to_date_string()

        day = pendulum.parse(load_date).date()

        if not (
            pendulum.date(2025, 1, 1)
            <= day
            <= pendulum.date(2025, 1, 31)
        ):
            raise ValueError(f"Unsupported date: {day}")

        daily_dir = ROOT / "data" / "daily" / load_date

        required_files = [
            daily_dir / "network_kpi.csv",
            daily_dir / "network_events.json",
        ]

        for path in required_files:
            if not path.is_file():
                raise FileNotFoundError(path)

            print(f"Found: {path}")

        return load_date

    @task
    def load_raw_data(load_date):
        import load_raw

        conn_id = get_current_context()["params"][
            "postgres_conn_id"
        ]

        with closing(get_connection(conn_id)) as conn:
            load_raw.load_day(conn, load_date)

    @task
    def check_data_quality(load_date):
        import data_quality

        conn_id = get_current_context()["params"][
            "postgres_conn_id"
        ]

        with closing(get_connection(conn_id)) as conn:
            return data_quality.check_day(
                conn, load_date
            )

    @task
    def build_silver(load_date):
        import raw_to_silver

        conn_id = get_current_context()["params"][
            "postgres_conn_id"
        ]

        with closing(get_connection(conn_id)) as conn:
            raw_to_silver.build_day(conn, load_date)

    @task
    def build_gold(load_date):
        import build_gold as gold_module

        conn_id = get_current_context()["params"][
            "postgres_conn_id"
        ]

        with closing(get_connection(conn_id)) as conn:
            return gold_module.build_day(conn, load_date)

    @task
    def save_dq_report(result):
        import pandas as pd

        report_dir = ROOT / "reports" / "daily"
        report_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        load_date = result["load_date"]

        path = report_dir / f"dq_{load_date}.csv"

        pd.DataFrame([result]).to_csv(
            path,
            index=False,
            encoding="utf-8-sig"
        )

        print(f"DQ report saved: {path}")

    load_date = check_source_files()

    raw = load_raw_data(load_date)
    dq = check_data_quality(load_date)
    silver = build_silver(load_date)
    gold = build_gold(load_date)
    report = save_dq_report(dq)

    raw >> dq >> silver >> gold >> report


telecom_pipeline()
