from pathlib import Path

import pandas as pd
import numpy as np

from config import (
    SEED,
    TOTAL_CELLS,
    REGIONS,
    CITY_COORDINATES,
    TECHNOLOGIES,
    TECHNOLOGY_PROBABILITIES,
    VENDORS,
    START_DATE
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/synthetic"

rng = np.random.default_rng(SEED)

original = pd.read_csv(ROOT / "data/original/telecom_original.csv")

original_ids = set(original["tower_id"].unique())

count_4g = int(TOTAL_CELLS * TECHNOLOGY_PROBABILITIES[0])

technologies = ([TECHNOLOGIES[0]] * count_4g + [TECHNOLOGIES[1]] * (TOTAL_CELLS - count_4g))

rng.shuffle(technologies)

records = []

cell_id = 1

for region, settings in REGIONS.items():

    cities = settings["cities"]
    number_of_cells = settings["cells"]

    selected_cities = cities + rng.choice(
        cities,
        size=number_of_cells - len(cities),
        p=[0.6, 0.25, 0.15]
    ).tolist()

    for city in selected_cities:

        latitude, longitude, timezone = (CITY_COORDINATES[city])

        technology = technologies[cell_id - 1]

        vendor = rng.choice(VENDORS)

        # Тип оборудования и период установки
        if technology == "4G":
            equipment_type = "eNodeB"
            first_date = pd.Timestamp("2014-01-01")

        else:
            equipment_type = "gNodeB"
            first_date = pd.Timestamp("2020-01-01")

        last_date = (pd.Timestamp(START_DATE) - pd.Timedelta(days=1))

        total_days = (last_date - first_date).days

        installation_date = ( first_date  + pd.Timedelta( days=int(rng.integers(0, total_days + 1))))

        if cell_id in original_ids:
            source = "practicum_id"
        else:
            source = "synthetic"

        records.append({
            "cell_id": cell_id,
            "region": region,
            "city": city,
            "technology": technology,
            "installation_date": (
                installation_date.strftime("%Y-%m-%d")
            ),
            "equipment_type": equipment_type,
            "vendor": vendor,
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "source": source
        })

        cell_id += 1

df = pd.DataFrame(records)

assert len(df) == TOTAL_CELLS

assert df["cell_id"].is_unique

assert original_ids.issubset(set(df["cell_id"]))

assert df.isna().sum().sum() == 0

assert df["city"].nunique() == 30

assert (pd.to_datetime(df["installation_date"]) < pd.Timestamp(START_DATE)).all()

OUTPUT.mkdir(parents=True, exist_ok=True)

df.to_csv(
    OUTPUT / "network_infrastructure.csv",
    index=False,
    encoding="utf-8-sig"
)


# Вывод статистики
print("\nNETWORK INFRASTRUCTURE")

print("Records:", len(df))
print("Regions:", df["region"].nunique())
print("Cities:", df["city"].nunique())

print("\nTECHNOLOGIES:")
print(df["technology"].value_counts())

print("\nREGIONS:")
print(df["region"].value_counts())

print("\nVENDORS:")
print(df["vendor"].value_counts())

print("\nSOURCE:")
print(df["source"].value_counts())

print("\nMISSING VALUES:")
print(df.isna().sum())

print("\nDUPLICATES:")
print(df["cell_id"].duplicated().sum())

print("\nFIRST ROWS:")
print(df.head(10).to_string(index=False))

print("\nInfrastructure saved successfully.")