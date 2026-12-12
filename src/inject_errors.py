from pathlib import Path
import json

import pandas as pd
import numpy as np

from config import SEED


ROOT = Path(__file__).resolve().parents[1]
DAILY = ROOT / "data/daily"
LOG = DAILY / "_injected_errors.csv"

rng = np.random.default_rng(SEED + 1)


# 1. КОЛИЧЕСТВО ОШИБОК
# Ошибки добавляются только в файлы data/daily,
# файлы data/synthetic не меняются

KPI_ERRORS = {
    "missing_latency": 40,
    "invalid_latency": 20,
    "negative_latency": 20,
    "packet_loss_over_100": 20,
    "prb_over_100": 20,
    "invalid_timestamp": 10,
    "unknown_cell": 20,
    "duplicate": 40,
    "late_record": 30,
    "technology_alias": 30
}

EVENT_ERRORS = {
    "unknown_cell": 10,
    "invalid_severity": 10,
    "missing_event_type": 5,
    "duplicate": 10
}


# 2. ЗАГРУЗКА ФАЙЛОВ ПО ДНЯМ

days = sorted(p.name for p in DAILY.iterdir() if p.is_dir())

# Если журнал новее файлов, ошибки уже добавлены
if LOG.exists():

    newest = max(
        (DAILY / day / "network_kpi.csv").stat().st_mtime
        for day in days
    )

    if LOG.stat().st_mtime > newest:
        print("Errors already injected. Run split_daily.py to start again.")
        raise SystemExit

kpi = {
    day: pd.read_csv(
        DAILY / day / "network_kpi.csv",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig"
    )
    for day in days
}

events = {
    day: pd.DataFrame(
        json.loads((DAILY / day / "network_events.json").read_text(encoding="utf-8"))
    )
    for day in days
}

log = []

next_cell = 9001


def pick(frames):
    day = days[int(rng.integers(len(days)))]
    return day, int(rng.integers(len(frames[day])))


# 3. ОШИБКИ В KPI

for error, count in KPI_ERRORS.items():

    for _ in range(count):

        day, i = pick(kpi)

        df = kpi[day]

        key = f"cell_id={df.at[i, 'cell_id']}, timestamp={df.at[i, 'timestamp']}"

        if error == "missing_latency":
            df.at[i, "latency"] = ""

        elif error == "invalid_latency":
            df.at[i, "latency"] = "n/a"

        elif error == "negative_latency":
            df.at[i, "latency"] = str(-round(float(rng.uniform(1, 50)), 2))

        elif error == "packet_loss_over_100":
            df.at[i, "packet_loss"] = str(round(float(rng.uniform(101, 150)), 2))

        elif error == "prb_over_100":
            df.at[i, "prb_utilization"] = str(round(float(rng.uniform(101, 130)), 2))

        elif error == "invalid_timestamp":
            df.at[i, "timestamp"] = "2025-13-45 99:00:00"

        elif error == "technology_alias":
            df.at[i, "technology"] = "lte" if df.at[i, "technology"] == "4G" else "nr"

        elif error == "unknown_cell":
            row = df.iloc[[i]].copy()
            row["cell_id"] = str(next_cell)
            key = f"cell_id={next_cell}, timestamp={df.at[i, 'timestamp']}"
            next_cell += 1
            kpi[day] = pd.concat([df, row], ignore_index=True)

        elif error == "duplicate":
            kpi[day] = pd.concat([df, df.iloc[[i]]], ignore_index=True)

        # Запись переносится в файл одного из следующих 5 дней
        elif error == "late_record":
            later = [d for d in days if d > day][:5]
            if not later:
                continue
            target = later[int(rng.integers(len(later)))]
            kpi[target] = pd.concat([kpi[target], df.iloc[[i]]], ignore_index=True)
            kpi[day] = df.drop(index=i).reset_index(drop=True)
            key += f", moved to {target}"

        log.append({
            "day": day,
            "file": "network_kpi.csv",
            "error_type": error,
            "key": key
        })


# 4. ОШИБКИ В СОБЫТИЯХ

for error, count in EVENT_ERRORS.items():

    for _ in range(count):

        day, i = pick(events)

        df = events[day]

        key = f"event_id={df.at[i, 'event_id']}"

        if error == "unknown_cell":
            df.at[i, "cell_id"] = next_cell
            next_cell += 1

        elif error == "invalid_severity":
            df.at[i, "severity"] = "URGENT"

        elif error == "missing_event_type":
            df.at[i, "event_type"] = None

        elif error == "duplicate":
            events[day] = pd.concat([df, df.iloc[[i]]], ignore_index=True)

        log.append({
            "day": day,
            "file": "network_events.json",
            "error_type": error,
            "key": key
        })


# 5. СОХРАНЕНИЕ

for day in days:

    kpi[day].to_csv(
        DAILY / day / "network_kpi.csv",
        index=False,
        encoding="utf-8-sig"
    )

    (DAILY / day / "network_events.json").write_text(
        events[day].to_json(orient="records", indent=2, force_ascii=False),
        encoding="utf-8"
    )

log = pd.DataFrame(log)

log.to_csv(LOG, index=False, encoding="utf-8-sig")

print("\nINJECTED ERRORS")
print(log.groupby(["file", "error_type"]).size().to_string())

print("\nTotal:", len(log))
print("Log saved:", LOG.relative_to(ROOT))
