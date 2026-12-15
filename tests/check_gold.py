"""Интеграционные тесты на пустой PostgreSQL. Все изменения откатываются."""

import argparse
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import db
from build_gold import build_day, check_gold


class GoldTests(unittest.TestCase):
    def setUp(self):
        conn = self.conn = db.get_connection()
        self.addCleanup(conn.close)
        self.addCleanup(conn.rollback)
        cur = self.cur = conn.cursor()
        self.addCleanup(cur.close)
        cur.execute("SELECT to_regnamespace('silver'), to_regnamespace('gold')")
        if cur.fetchone() != (None, None):
            self.fail("Для тестов нужна отдельная БД без схем silver и gold")

        cur.execute((db.SQL / "04_silver_tables.sql").read_text(encoding="utf-8"))
        ddl = (db.SQL / "05_gold_tables.sql").read_text(encoding="utf-8")
        cur.execute(ddl)
        cur.execute(ddl)  # проверяем повторную инициализацию
        cur.execute("""
            INSERT INTO silver.dim_cell (cell_id, region, city, technology, timezone)
            VALUES (1, 'Север', 'А', '4G', 'UTC'), (2, 'Север', 'А', '4G', 'UTC'),
                   (3, 'Юг', 'Б', '5G', 'Asia/Novosibirsk');
            INSERT INTO silver.calendar (date, is_workday, is_holiday, is_weekend)
            VALUES ('2025-01-09', true, false, false), ('2025-01-10', false, true, true);
            INSERT INTO silver.network_kpi
                (cell_id, measured_at, local_date, local_hour, latency, prb_utilization,
                 congestion, is_late, load_date, raw_id)
            VALUES
                (1, '2025-01-09 10:00+00', '2025-01-09', 10, 10, 20, false, false, '2025-01-09', 1),
                (2, '2025-01-09 10:00+00', '2025-01-09', 10, 30, 80, true,  true,  '2025-01-14', 2),
                (1, '2025-01-09 11:00+00', '2025-01-09', 11, 20, NULL, NULL, false, '2025-01-09', 3),
                (3, '2025-01-09 18:00+00', '2025-01-10',  1, 40, 35, NULL, false, '2025-01-09', 4),
                (1, '2025-01-11 17:00+00', '2025-01-11', 17, 15, 25, true, false, '2025-01-11', 5)
        """)

    def test_region_daily(self):
        self.cur.execute("""
            SELECT kpi_rows, observed_cells, avg_latency, p95_latency, prb_samples,
                   avg_prb_utilization_pct, congestion_samples, congestion_pct
            FROM gold.v_region_daily WHERE local_date = '2025-01-09'
        """)
        self.assertEqual(self.cur.fetchall(), [(3, 2, 20, 29, 2, 50, 2, 50)])
        self.cur.execute("SELECT congestion_pct FROM gold.v_region_daily WHERE technology = '5G'")
        self.assertEqual(self.cur.fetchone(), (None,))

    def test_hourly(self):
        self.cur.execute("""
            SELECT technology, local_hour, day_type, kpi_rows, avg_prb_utilization_pct
            FROM gold.v_hourly_profile ORDER BY local_hour
        """)
        self.assertEqual(self.cur.fetchall(), [
            ("5G", 1, "holiday", 1, 35),
            ("4G", 10, "workday", 2, 50),
            ("4G", 11, "workday", 1, None),
            ("4G", 17, "unknown", 1, 25),
        ])

    def test_load_dates(self):
        day = build_day(self.conn, "2025-01-09")
        self.assertEqual(day["local_dates"], ["2025-01-09", "2025-01-10"])
        self.assertEqual(day["selected_rows"], 3)
        self.assertEqual(day, build_day(self.conn, "2025-01-09"))
        self.assertEqual(build_day(self.conn, "2025-01-12")["status"], "empty")

    def test_late_change_and_removal(self):
        self.assertEqual(build_day(self.conn, "2025-01-14")["local_dates"], ["2025-01-09"])
        self.cur.execute("UPDATE silver.network_kpi SET latency = 60 WHERE is_late")
        self.cur.execute("SELECT avg_latency FROM gold.v_region_daily WHERE local_date = '2025-01-09'")
        self.assertEqual(self.cur.fetchone(), (30,))
        self.cur.execute("DELETE FROM silver.network_kpi WHERE is_late")
        stats = build_day(self.conn, "2025-01-14")
        self.assertEqual(stats["status"], "empty")
        for name in ("region_daily", "hourly_profile"):
            self.assertEqual(stats[name]["measurements"], 4)

    def test_wrong_totals_raise(self):
        self.cur.execute("ALTER VIEW gold.v_region_daily RENAME TO original_daily")
        self.cur.execute("CREATE VIEW gold.v_region_daily AS SELECT * FROM gold.original_daily WHERE false")
        with self.assertRaisesRegex(ValueError, "v_region_daily"):
            check_gold(self.conn)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Нужна отдельная пустая PostgreSQL")
    parser.add_argument("--database", required=True, help="Имя пустой тестовой базы")
    os.environ["PGDATABASE"] = parser.parse_args().database
    unittest.main(argv=[sys.argv[0]], verbosity=2)
