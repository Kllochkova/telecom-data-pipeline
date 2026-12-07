from airflow.sdk import dag, task
from airflow.providers.postgres.hooks.postgres import PostgresHook
import pendulum


@dag(
    dag_id="test_postgres_connection",
    description="Проверка подключения к PostgreSQL",
    start_date=pendulum.datetime(2026, 12, 7, tz="UTC"),
    schedule=None,
    catchup=False,
    tags=["telecom", "test"],
)
def test_postgres_connection():

    @task
    def check_database():
        hook = PostgresHook(
            postgres_conn_id="telecom_postgres"
        )

        result = hook.get_first(
            "SELECT current_database(), current_user;"
        )

        print(f"Database: {result[0]}")
        print(f"User: {result[1]}")

        if result != ("telecom_db", "telecom_user"):
            raise ValueError("Incorrect database or user")

    @task
    def check_schemas():
        hook = PostgresHook(
            postgres_conn_id="telecom_postgres"
        )

        records = hook.get_records("""
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name IN ('raw', 'silver', 'gold')
            ORDER BY schema_name;
        """)

        schemas = {row[0] for row in records}

        print(f"Schemas: {sorted(schemas)}")

        if schemas != {"raw", "silver", "gold"}:
            raise ValueError("Required schemas are missing")

        print("All required schemas exist")

    check_database() >> check_schemas()


test_postgres_connection()