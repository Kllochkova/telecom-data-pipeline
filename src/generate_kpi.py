from pathlib import Path

import pandas as pd
import numpy as np

from config import SEED, TOTAL_KPI, START_DATE, END_DATE


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

rng = np.random.default_rng(SEED)


# 1. ЗАГРУЗКА ИСТОЧНИКОВ

original = pd.read_csv(DATA / "original/telecom_original.csv")

infrastructure = pd.read_csv(DATA / "synthetic/network_infrastructure.csv")

weather = pd.read_csv(DATA / "external/weather/historical_weather.csv")

calendar = pd.read_csv(DATA / "external/holidays/production_calendar.csv")

original["timestamp"] = pd.to_datetime(original["timestamp"],utc=True)

weather["timestamp"] = pd.to_datetime(weather["timestamp"],utc=True)

original = original.rename(columns={"tower_id": "cell_id"})

original["source"] = "practicum"

number_of_new_rows = TOTAL_KPI - len(original)

print("Original records:", len(original))
print("New records:", number_of_new_rows)


# 2. ПОДГОТОВКА НАУЧНЫХ ДАННЫХ

telecom = {}

files = sorted((DATA / "external/telecom/Dataset_01").rglob("*.csv"))

for file in files:

    technology = "4G" if "LTE" in file.name else "5G"

    columns = {
        "Base station": "base_station",
        "Sector": "sector",
        "Timestamp": "timestamp",
        f"{technology} RRC users": "rrc_users",
        f"{technology} RB utilization": "prb_utilization",
        f"{technology} data volume DL": "traffic_dl",
        f"{technology} data volume UL": "traffic_ul"
    }

    df = pd.read_csv(file,usecols=list(columns.keys())).rename(columns=columns)

    df = df.dropna()

    df["timestamp"] = pd.to_datetime(df["timestamp"],utc=True)

    df["timestamp"] = df["timestamp"].dt.floor("h")

    # Агрегируем 15-минутные измерения
    hourly = df.groupby(
        ["base_station", "sector", "timestamp"]
    ).agg(
        rrc_users=("rrc_users", "mean"),
        prb_utilization=("prb_utilization", "mean"),
        traffic_dl=("traffic_dl", "sum"),
        traffic_ul=("traffic_ul", "sum"),
        measurements=("rrc_users", "count")
    ).reset_index()

    hourly = hourly[
        hourly["measurements"] == 4
    ].copy()

    hourly["traffic_volume"] = (
        hourly["traffic_dl"]
        + hourly["traffic_ul"]
    )

    # Переводим время в местное время Словакии
    hourly["hour"] = (
        hourly["timestamp"]
        .dt.tz_convert("Europe/Bratislava")
        .dt.hour
    )

    telecom[technology] = hourly

    print(
        technology,
        "valid hourly records:",
        len(hourly)
    )


# 3. ГЕНЕРАЦИЯ ВРЕМЕННЫХ МЕТОК

timestamps = pd.date_range(
    start=START_DATE,
    end=pd.Timestamp(END_DATE) + pd.Timedelta(hours=23),
    freq="h",
    tz="UTC"
)

new_cells = infrastructure.loc[
    infrastructure["source"] == "synthetic",
    "cell_id"
].to_numpy()

possible = pd.MultiIndex.from_product(
    [new_cells, timestamps],
    names=["cell_id", "timestamp"]
).to_frame(index=False)

synthetic = possible.sample(
    n=number_of_new_rows,
    replace=False,
    random_state=SEED
).reset_index(drop=True)

synthetic["source"] = "synthetic"

kpi = pd.concat(
    [original, synthetic],
    ignore_index=True
)


# 4. ПРИСОЕДИНЯЕМ ИНФРАСТРУКТУРУ

kpi = kpi.merge(
    infrastructure[
        [
            "cell_id",
            "region",
            "city",
            "technology",
            "timezone"
        ]
    ],
    on="cell_id",
    how="left",
    validate="many_to_one"
)

for timezone, group in kpi.groupby("timezone"):

    local_time = (group["timestamp"].dt.tz_convert(timezone))

    kpi.loc[group.index, "local_hour"] = (local_time.dt.hour.to_numpy())

    kpi.loc[group.index, "date"] = (local_time.dt.strftime("%Y-%m-%d").to_numpy())

kpi["local_hour"] = kpi["local_hour"].astype(int)


# 5. ГИБРИДНАЯ ГЕНЕРАЦИЯ KPI

for (technology, hour), group in kpi.groupby(
    ["technology", "local_hour"]
):

    indices = group.index

    pool = telecom[technology]

    # Выбираем научные данные за аналогичный час
    pool = pool[pool["hour"] == hour]

    if pool.empty:
        pool = telecom[technology]

    sampled = pool.sample(
        n=len(indices),
        replace=True,
        random_state=int(rng.integers(0, 1_000_000))
    ).reset_index(drop=True)

    # Переносим связанные показатели
    kpi.loc[indices, "prb_utilization"] = (sampled["prb_utilization"].to_numpy())

    kpi.loc[indices, "traffic_volume"] = (sampled["traffic_volume"].to_numpy())

    # Находим только новые синтетические строки
    synthetic_mask = (group["source"] == "synthetic").to_numpy()

    synthetic_indices = indices[synthetic_mask]

    if len(synthetic_indices) == 0:
        continue

    # Относительная нагрузка научной сети
    mean_users = telecom[technology]["rrc_users"].mean()

    relative_load = (sampled.loc[synthetic_mask, "rrc_users"].to_numpy() / mean_users)

    # Переносим относительную нагрузку
    # в диапазон исходной базы Практикума
    users = np.clip(
        original["users_connected"].mean() * relative_load,
        original["users_connected"].min(),
        original["users_connected"].max()
    ).astype(int)

    kpi.loc[synthetic_indices, "users_connected"] = users

    # Bootstrap связанных исходных показателей
    base = original.sample(
        n=len(synthetic_indices),
        replace=True,
        random_state=int(rng.integers(0, 1_000_000))
    ).sort_values("users_connected")

    # Сопоставляем строки по уровню нагрузки
    ordered_indices = synthetic_indices[np.argsort(users)]

    metrics = [
        "download_speed",
        "upload_speed",
        "latency",
        "congestion"
    ]

    kpi.loc[ordered_indices, metrics] = (base[metrics].to_numpy())


# 6. ГЕНЕРАЦИЯ НЕДОСТАЮЩИХ KPI

# Используем download_speed как оценку DL throughput
kpi["throughput"] = kpi["download_speed"]

# Синтетическая модель потери пакетов
base_loss = rng.uniform(0.01,0.5,size=len(kpi))

load_effect = np.maximum(kpi["prb_utilization"] - 70,0) * 0.05

congestion_effect = kpi["congestion"] * rng.uniform(0.5,3.0,size=len(kpi))

kpi["packet_loss"] = np.clip(base_loss + load_effect + congestion_effect,0,100).round(3)


# 7. ПРИСОЕДИНЯЕМ ПОГОДУ

kpi = kpi.merge(
    weather.drop(columns=["timezone"]),
    on=["city", "timestamp"],
    how="left",
    validate="many_to_one"
)

# Преобразуем коды WMO в категории
def classify_weather(code):

    if code in [0, 1]:
        return "Clear"

    if code in [2, 3, 45, 48]:
        return "Cloudy"

    if code in [71, 73, 75, 77, 85, 86]:
        return "Snow"

    if code in [95, 96, 99]:
        return "Storm"

    if code in [
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        80, 81, 82
    ]:
        return "Rain"

    return "Other"


kpi["historical_weather"] = (kpi["weather_code"].apply(classify_weather))

mask = kpi["source"] == "synthetic"

kpi.loc[mask, "weather"] = (kpi.loc[mask, "historical_weather"])


# 8. ПРИСОЕДИНЯЕМ КАЛЕНДАРЬ

kpi = kpi.merge(
    calendar[
        [
            "date",
            "day_of_week",
            "is_weekend",
            "is_holiday",
            "is_workday"
        ]
    ],
    on="date",
    how="left",
    validate="many_to_one"
)


# 9. ФИНАЛЬНАЯ ПОДГОТОВКА

kpi["users_connected"] = (kpi["users_connected"].astype(int))
kpi["congestion"] = (kpi["congestion"].astype(int))

# Округляем только сгенерированные значения
numeric_columns = [
    "download_speed",
    "upload_speed",
    "latency",
    "throughput",
    "traffic_volume",
    "prb_utilization"
]

mask = kpi["source"] == "synthetic"

kpi.loc[mask, numeric_columns] = (kpi.loc[mask, numeric_columns].round(3))
kpi = kpi.sort_values(["timestamp", "cell_id"]).reset_index(drop=True)


# 10. ПРОВЕРКИ

assert len(kpi) == TOTAL_KPI

assert kpi.duplicated(["cell_id", "timestamp"]).sum() == 0

assert kpi["cell_id"].isin(infrastructure["cell_id"]).all()

assert kpi.isna().sum().sum() == 0, ("KPI dataset contains missing values")

assert kpi["cell_id"].nunique() == len(infrastructure)

assert kpi["prb_utilization"].between(0, 100).all()

assert kpi["packet_loss"].between(0, 100).all()

assert (kpi["latency"] >= 0).all()

assert (kpi["traffic_volume"] >= 0).all()

assert kpi["temperature"].notna().all()

assert kpi["source"].eq("practicum").sum() == len(original)


# 11. СОХРАНЕНИЕ

output = DATA / "synthetic/network_kpi.csv"

kpi.to_csv(
    output,
    index=False,
    encoding="utf-8-sig"
)

print("\nNETWORK KPI")

print("Records:", len(kpi))
print("Columns:", len(kpi.columns))
print("Cells:", kpi["cell_id"].nunique())

print("\nSOURCE:")
print(kpi["source"].value_counts())

print("\nTECHNOLOGIES:")
print(kpi["technology"].value_counts())

print("\nMISSING VALUES:")
print(kpi.isna().sum())

print("\nDUPLICATES:")
print(
    kpi.duplicated(
        ["cell_id", "timestamp"]
    ).sum()
)

print("\nSTATISTICS:")
print(
    kpi[
        [
            "users_connected",
            "latency",
            "throughput",
            "traffic_volume",
            "prb_utilization",
            "packet_loss"
        ]
    ].describe().round(2)
)

print("\nCORRELATIONS:")
print(
    kpi[
        [
            "users_connected",
            "latency",
            "traffic_volume",
            "prb_utilization",
            "packet_loss",
            "congestion"
        ]
    ].corr().round(3)
)

print("\nKPI saved successfully.")