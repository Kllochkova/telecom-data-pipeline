"""Графики Gold. Запуск из корня проекта: python src/visualize_gold.py --month 2025-01"""

import argparse
from calendar import monthrange
from contextlib import closing
from datetime import datetime, timedelta
from math import nan

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

import db


REPORTS = db.ROOT / "reports"
BLUE, TEAL, INK = "#3057A4", "#078178", "#142D46"


def chart(title, subtitle, ticks, xlabel):
    fig, ax = plt.subplots(figsize=(11, 5.2))
    fig.subplots_adjust(left=0.075, right=0.975, top=0.77, bottom=0.16)
    fig.text(0.075, 0.88, title, size=18, weight="bold", color=INK)
    fig.text(0.075, 0.81, subtitle, size=11, color="#486278")
    ax.set_xticks(ticks, [f"{i:02d}" for i in ticks])
    ax.set_xlim(min(ticks) - 0.6, max(ticks) + 0.6)
    ax.set_xlabel(xlabel, labelpad=10, color=INK)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}%".replace(".", ",")))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#DAE4ED")
    ax.tick_params(length=0, pad=6, colors=INK)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return ax


def save(ax, filename):
    if ax.has_data():
        ax.set_ylim(0, max(1, ax.get_ylim()[1] * 1.12))
    else:
        print(f"{filename} — нет измерений для выбранных условий")
        ax.text(0.5, 0.5, "Нет измерений", transform=ax.transAxes, ha="center")
    REPORTS.mkdir(exist_ok=True)
    ax.figure.savefig(REPORTS / filename, dpi=160)
    plt.close(ax.figure)
    print(REPORTS / filename)


def region_daily(cur, start):
    count = monthrange(start.year, start.month)[1]
    # Объединяем счётчики регионов, чтобы учесть разное число наблюдений.
    cur.execute("""
        SELECT local_date, technology,
               100.0 * SUM(congested_rows) / NULLIF(SUM(congestion_samples), 0)
        FROM gold.v_region_daily
        WHERE local_date >= %s AND local_date < %s
        GROUP BY local_date, technology
    """, (start, start + timedelta(days=count)))
    values = {(d.day, tech): float(pct) for d, tech, pct in cur.fetchall() if pct is not None}
    days = range(1, count + 1)
    ax = chart("Доля измерений с перегрузкой сети",
               f"Все регионы за {start:%m.%Y}  ·  Учтены измерения с известным признаком перегрузки",
               days, "День месяца по местному времени станции")
    for tech, color, marker in [("4G", BLUE, "o"), ("5G", TEAL, "s")]:
        if any((day, tech) in values for day in days):
            # Пропуски разрывают линию, чтобы не изображать их как 0%.
            y = [values.get((day, tech), nan) for day in days]
            ax.plot(days, y, color=color, marker=marker, markersize=5, lw=2, label=tech)
    if values:
        ax.legend(ncol=2, frameon=False, loc="upper right")
    save(ax, "region_daily.png")


def hourly_4g(cur):
    # PRB уже в процентах. Вес каждого региона равен числу измерений.
    cur.execute("""
        SELECT local_hour, SUM(avg_prb_utilization_pct * prb_samples)
                           / NULLIF(SUM(prb_samples), 0)
        FROM gold.v_hourly_profile
        WHERE technology = %s AND day_type = %s
        GROUP BY local_hour
        ORDER BY local_hour
    """, ("4G", "workday"))
    values = {hour: float(pct) for hour, pct in cur.fetchall() if pct is not None}
    ax = chart("Загрузка радиоресурсов 4G по часам",
               "Средняя занятость радиоресурсов  ·  Рабочие дни за весь загруженный период",
               range(24), "Местный час станции")
    if values:
        extremes = {min(values, key=values.get), max(values, key=values.get)}
        for hour, pct in values.items():
            ax.bar(hour, pct, color=BLUE if hour in extremes else TEAL)
            if hour in extremes:
                ax.annotate(f"{pct:.2f}%".replace(".", ","), (hour, pct),
                            xytext=(0, 6), textcoords="offset points", ha="center", color=INK)
    save(ax, "hourly_4g.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сохранить два графика Gold в reports/")
    parser.add_argument("--month", default="2025-01", help="Месяц дневного графика, ГГГГ-ММ")
    args = parser.parse_args()
    try:
        first_day = datetime.strptime(args.month, "%Y-%m").date()
    except ValueError:
        parser.error("Укажи месяц в формате ГГГГ-ММ")
    with closing(db.get_connection()) as conn, conn.cursor() as cursor:
        region_daily(cursor, first_day)
        hourly_4g(cursor)
