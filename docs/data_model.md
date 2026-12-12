
# Модель хранения данных

Описание слоев хранилища, таблиц и порядка загрузки данных.

## 1. Слои хранилища

```mermaid
flowchart LR
    A[data/daily] --> B[raw]
    B --> C[Проверки качества]
    C --> D[silver]
    C --> E[quarantine]
    D --> F[gold]
```

| Слой | Назначение |
|---|---|
| raw | Данные в исходном виде |
| quarantine | Записи с ошибками |
| silver | Очищенные данные |
| gold | Аналитические витрины |

## 2. SQL-скрипты

Скрипты выполняются по порядку в базе `telecom_db`.

| Файл | Содержание |
|---|---|
| `sql/01_create_schemas.sql` | Схемы raw, silver, gold |
| `sql/02_raw_tables.sql` | Таблицы слоя raw |
| `sql/03_quarantine.sql` | Таблица quarantine |
| `sql/04_silver_tables.sql` | Таблицы слоя silver |

Скрипты можно запускать повторно.

Создать все таблицы можно одной командой:

```bash
python src/load_raw.py --init
```

## 3. Слой raw

В raw все колонки имеют тип TEXT.
Данные сохраняются в том виде, в котором пришли.

Служебные колонки:

- `raw_id` - номер строки;
- `load_date` - день загрузки;
- `source_file` - исходный файл;
- `loaded_at` - время загрузки.

| Таблица | Источник | Загрузка |
|---|---|---|
| `raw.network_kpi` | `data/daily/<день>/network_kpi.csv` | По дням |
| `raw.network_events` | `data/daily/<день>/network_events.json` | По дням |
| `raw.network_infrastructure` | `data/daily/network_infrastructure.csv` | Полностью |
| `raw.weather_hourly` | `data/external/weather/historical_weather.csv` | Полностью |
| `raw.production_calendar` | `data/external/holidays/production_calendar.csv` | Полностью |

Перед загрузкой дня удаляются строки за этот же день.
Поэтому повторный запуск не создает дублей.

Если в файле нет нужной колонки, загрузка останавливается с ошибкой.

## 4. Quarantine

В таблицу `quarantine.records` попадают записи,
которые не прошли проверки.

| Колонка | Описание |
|---|---|
| `source_table` | Таблица raw |
| `raw_id` | Номер строки в raw |
| `load_date` | День загрузки |
| `check_name` | Название проверки |
| `reason` | Причина ошибки |
| `record` | Исходная строка в формате JSON |

Префиксы `check_name`:

- `dq_` - проверки качества данных;
- `p3_` - ошибки при очистке данных.

Проверки качества выполняются до перехода в silver.
Скрипт `src/data_quality.py` проверяет KPI и записывает нарушения
с префиксом `dq_`; существующая очистка `raw_to_silver.py`
дополняет контроль технических ошибок с префиксом `p3_`.
Записи из quarantine в silver не попадают.

## 5. Слой silver

| Таблица | Ключ | Содержание |
|---|---|---|
| `silver.dim_cell` | `cell_id` | Справочник базовых станций |
| `silver.weather_hourly` | `city, measured_at` | Погода по часам |
| `silver.calendar` | `date` | Производственный календарь |
| `silver.network_kpi` | `cell_id, measured_at` | Показатели сети по часам |
| `silver.network_events` | `event_id` | События сети |

Представление `silver.v_kpi_enriched` объединяет KPI,
справочник, погоду и календарь.
Его можно использовать для построения витрин.

При очистке выполняется:

- приведение типов;
- перевод времени в UTC;
- нормализация значений (`lte` → `4G`, `nr` → `5G`);
- удаление дублей;
- проверка `cell_id` по справочнику;
- обработка запоздавших записей.

Запоздавшие записи сохраняются с признаком `is_late = true`.

## 6. Тестовые ошибки

Генератор создает данные без ошибок.
Для проверки pipeline скрипт `src/inject_errors.py`
добавляет ошибки в файлы `data/daily`.

| Ошибка | Количество | Обработка |
|---|---|---|
| Некорректное значение или дата | 30 | quarantine |
| Неизвестный `cell_id` | 20 | quarantine |
| Дубли строк | 40 | Удаляются |
| Запоздавшие записи | 30 | silver, `is_late` |
| `lte` / `nr` вместо `4G` / `5G` | 30 | Нормализуются |
| Пустой `latency` | 40 | Проверки качества |
| Значения вне диапазона | 60 | Проверки качества |
| Ошибки в событиях | 35 | quarantine / удаляются |

Список добавленных ошибок сохраняется в файл
`data/daily/_injected_errors.csv`.

## 7. Запуск

Скопировать `.env.example` в `.env` и указать пароль PostgreSQL.

```bash
python src/main.py
python src/load_raw.py --init
python src/load_raw.py --reference
python src/raw_to_silver.py --reference
python src/load_raw.py --all
python src/data_quality.py --all
python src/raw_to_silver.py --all
```

Ожидаемый результат:

| Таблица | Строк |
|---|---|
| `silver.dim_cell` | 500 |
| `silver.network_kpi` | 49 970 |
| `silver.network_events` | 4 975 |
| `quarantine.records` | 75 |

## 8. Запуск из Airflow

Функции принимают подключение к базе,
поэтому их можно вызвать из DAG:

```python
from airflow.providers.postgres.hooks.postgres import PostgresHook

import load_raw
import data_quality
import raw_to_silver

conn = PostgresHook(postgres_conn_id="telecom_postgres").get_conn()

load_raw.load_day(conn, "2025-01-05")
data_quality.check_day(conn, "2025-01-05")
raw_to_silver.build_day(conn, "2025-01-05")
```

Порядок задач: загрузка в raw → `data_quality.py` → `raw_to_silver.py`.
