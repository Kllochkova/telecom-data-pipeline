from pathlib import Path

import pandas as pd
import numpy as np

from config import SEED, TOTAL_EVENTS


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/synthetic"

rng = np.random.default_rng(SEED)


# 1. ЗАГРУЗКА ДАННЫХ

kpi = pd.read_csv(DATA / "network_kpi.csv")
infrastructure = pd.read_csv(DATA / "network_infrastructure.csv")
kpi["timestamp"] = pd.to_datetime(kpi["timestamp"],utc=True)
records = []

# 2. ГЕНЕРАЦИЯ СОБЫТИЙ НА ОСНОВЕ KPI

for row in kpi.itertuples(index=False):

    if row.latency >= 150:

        severity = (
            "MAJOR"
            if row.latency >= 180
            else "WARNING"
        )

        records.append({
            "cell_id": row.cell_id,
            "event_timestamp": row.timestamp,
            "event_type": "HIGH_LATENCY",
            "severity": severity,
            "description": (
                f"High latency: {row.latency:.2f}"
            )
        })

    if row.congestion == 1:

        records.append({
            "cell_id": row.cell_id,
            "event_timestamp": row.timestamp,
            "event_type": "NETWORK_CONGESTION",
            "severity": "MAJOR",
            "description": (
                f"Network congestion. "
                f"Connected users: {row.users_connected}"
            )
        })

    if row.packet_loss >= 1:

        severity = (
            "MAJOR"
            if row.packet_loss >= 2.5
            else "WARNING"
        )

        records.append({
            "cell_id": row.cell_id,
            "event_timestamp": row.timestamp,
            "event_type": "PACKET_LOSS",
            "severity": severity,
            "description": (
                f"Packet loss: {row.packet_loss:.2f}%"
            )
        })

    if row.prb_utilization >= 70:

        severity = (
            "CRITICAL"
            if row.prb_utilization >= 90
            else "MAJOR"
        )

        records.append({
            "cell_id": row.cell_id,
            "event_timestamp": row.timestamp,
            "event_type": "HIGH_PRB_UTILIZATION",
            "severity": severity,
            "description": (
                f"PRB utilization: "
                f"{row.prb_utilization:.2f}%"
            )
        })

    if row.throughput <= 10:

        records.append({
            "cell_id": row.cell_id,
            "event_timestamp": row.timestamp,
            "event_type": "LOW_THROUGHPUT",
            "severity": "WARNING",
            "description": (
                f"Low throughput: {row.throughput:.2f}"
            )
        })


events = pd.DataFrame(records)

print("Potential KPI events:", len(events))

print("\nPOTENTIAL EVENT TYPES:")
print(events["event_type"].value_counts())


# 3. ВЫБОРКА СОБЫТИЙ
# 95% событий связаны с KPI
# 5% — плановое обслуживание

maintenance_count = int(TOTAL_EVENTS * 0.05)
incident_count = TOTAL_EVENTS - maintenance_count
assert len(events) >= incident_count

events = events.sample(
    n=incident_count,
    replace=False,
    random_state=SEED
).reset_index(drop=True)


# 4. ПЛВНОВОЕ ОБСЛУЖИВАНИЕ

maintenance = kpi.sample(
    n=maintenance_count,
    replace=False,
    random_state=SEED
)[["cell_id", "timestamp"]].copy()

maintenance = maintenance.rename(
    columns={"timestamp": "event_timestamp"}
)

maintenance["event_type"] = "SCHEDULED_MAINTENANCE"

maintenance["severity"] = "INFO"

maintenance["description"] = (
    "Scheduled base station maintenance"
)

events = pd.concat(
    [events, maintenance],
    ignore_index=True
)


# 5. СТАТУСЫ УСТРАНЕНИЯ

events["resolution_status"] = rng.choice(
    ["RESOLVED", "IN_PROGRESS", "OPEN"],
    size=len(events),
    p=[0.85, 0.10, 0.05]
)

events["source"] = "synthetic"

events = events.sort_values(
    ["event_timestamp", "cell_id", "event_type"]
).reset_index(drop=True)

events.insert(
    0,
    "event_id",
    np.arange(1, len(events) + 1)
)


# 6. ПРОВЕРКИ КАЧЕСТВА

assert len(events) == TOTAL_EVENTS

assert events["event_id"].is_unique

assert events.isna().sum().sum() == 0
assert events["cell_id"].isin(
    infrastructure["cell_id"]
).all()

assert events.duplicated(
    ["cell_id", "event_timestamp", "event_type"]
).sum() == 0

# Проверяем наличие соответствующего KPI

linked = events.merge(
    kpi[["cell_id", "timestamp"]],
    left_on=["cell_id", "event_timestamp"],
    right_on=["cell_id", "timestamp"],
    how="left",
    validate="many_to_one"
)

assert linked["timestamp"].notna().all()


# 7. СОХРАНЕНИЕ В JSON

events.to_json(
    DATA / "network_events.json",
    orient="records",
    indent=2,
    force_ascii=False,
    date_format="iso"
)


# 8. ВЫВОД РЕЗУЛЬТАТОВ

print("\nNETWORK EVENTS")

print("Records:", len(events))

print("Columns:", len(events.columns))

print("Cells:", events["cell_id"].nunique())

print("\nEVENT TYPES:")
print(events["event_type"].value_counts())

print("\nSEVERITY:")
print(events["severity"].value_counts())

print("\nRESOLUTION STATUS:")
print(events["resolution_status"].value_counts())

print("\nMISSING VALUES:")
print(events.isna().sum())

print("\nDUPLICATES:")
print(
    events.duplicated(
        ["cell_id", "event_timestamp", "event_type"]
    ).sum()
)

print("\nFIRST ROWS:")
print(events.head(5).to_string(index=False))

print("\nEvents saved successfully.")