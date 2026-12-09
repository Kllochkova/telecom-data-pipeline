from pathlib import Path
import shutil

import pandas as pd

from config import START_DATE, END_DATE


ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "data/synthetic"
OUTPUT = ROOT / "data/daily"

OUTPUT.mkdir(parents=True, exist_ok=True)


# 1. ЗАГРУЗКА ОСНОВНЫХ ДАТАСЕТОВ

kpi = pd.read_csv(SOURCE / "network_kpi.csv")

events = pd.read_json(SOURCE / "network_events.json")

kpi["timestamp"] = pd.to_datetime(kpi["timestamp"],utc=True)

events["event_timestamp"] = pd.to_datetime(events["event_timestamp"],utc=True)

# 2. КОПИРОВАНИЕ СПРАВОЧНИКА

shutil.copy2(
    SOURCE / "network_infrastructure.csv",
    OUTPUT / "network_infrastructure.csv"
)


# 3. РАЗДЕЛЕНИЕ ПО ДНЯМ

dates = pd.date_range(
    start=START_DATE,
    end=END_DATE,
    freq="D",
    tz="UTC"
)

total_kpi = 0
total_events = 0

for day in dates:

    next_day = day + pd.Timedelta(days=1)

    date_name = day.strftime("%Y-%m-%d")

    day_folder = OUTPUT / date_name

    day_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    daily_kpi = kpi[
        (kpi["timestamp"] >= day)
        & (kpi["timestamp"] < next_day)
    ]

    daily_events = events[
        (events["event_timestamp"] >= day)
        & (events["event_timestamp"] < next_day)
    ]

    daily_kpi.to_csv(
        day_folder / "network_kpi.csv",
        index=False,
        encoding="utf-8-sig"
    )

    daily_events.to_json(
        day_folder / "network_events.json",
        orient="records",
        indent=2,
        force_ascii=False,
        date_format="iso"
    )

    total_kpi += len(daily_kpi)
    total_events += len(daily_events)

    print(
        f"{date_name}: "
        f"KPI = {len(daily_kpi)}, "
        f"Events = {len(daily_events)}"
    )


# 4. ИТОГОВАЯ ИНФОРМАЦИЯ

print("\nDAILY DATASETS")

print("Days:", len(dates))
print("Total KPI:", total_kpi)
print("Total events:", total_events)

print("\nDaily files saved successfully.")