
# Telecom Data Pipeline

> Командный проект в рамках хакатона **Data Engineer — Telecom Data**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-017CEE?style=flat-square&logo=apacheairflow&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat-square&logo=pandas&logoColor=white)

---

## Цель проекта

Разработка воспроизводимого ETL/ELT pipeline для загрузки,
обработки и контроля качества телекоммуникационных данных
с последующим формированием аналитических витрин.

## Основные задачи

- Загрузка данных из разнородных источников.
- Генерация синтетических телекоммуникационных данных.
- Организация многослойной архитектуры хранения.
- Автоматизация проверок качества данных.
- Обработка некорректных записей в quarantine.
- Формирование аналитических витрин.
- Оркестрация pipeline с помощью Apache Airflow.
- Визуализация и анализ результатов.

## Технологический стек

| Технология | Назначение |
|---|---|
| Python | Загрузка и обработка данных |
| PostgreSQL | Хранение данных |
| Apache Airflow | Оркестрация pipeline |
| Pandas | Преобразование и анализ данных |
| SQL | Трансформации и аналитические витрины |
| Matplotlib | Визуализация результатов |
| Git / GitHub | Контроль версий и командная разработка |

## Структура репозитория

```text
telecom-data-pipeline/
├── dags/          # DAG для Apache Airflow
├── data/          # Исходные и синтетические данные
├── src/           # Python-скрипты
├── sql/           # SQL-скрипты и витрины
├── docs/          # Документация и архитектура
├── reports/       # DQ-отчёты и графики
├── notebooks/     # Исследование и анализ данных
├── .gitignore
└── README.md
```

## Источники данных

| Источник | Описание |
|---|---|
| Network KPI | Показатели производительности сети |
| Network Events | События сетевого оборудования |
| Network Infrastructure | Справочник базовых станций |
| External Data | Дополнительные открытые данные |

## Data Quality

В pipeline планируется реализовать автоматические проверки:

- Уникальность ключей.
- Полнота данных.
- Допустимые диапазоны KPI.
- Ссылочная целостность.
- Контроль схемы и свежести данных.

Для KPI реализованы три проверки: обязательность и неотрицательность `latency`,
диапазон `packet_loss` (0–100) и диапазон `prb_utilization` (0–100).
Нарушения записываются в общую `quarantine.records` с префиксом `dq_`;
технические ошибки преобразования обрабатываются существующим этапом `raw_to_silver.py`
с префиксом `p3_`. Сводка проверок сохраняется в `reports/data_quality_report.csv`.
Некорректные записи не попадают в silver.


## Архитектура проекта

Проект построен на многослойной архитектуре хранения данных
с использованием PostgreSQL и Apache Airflow.

![Telecom Data Pipeline Architecture](docs/architecture.png)

[Редактируемый исходник архитектуры](docs/architecture.drawio)

### Слои хранения данных

| Слой | Назначение |
|---|---|
| **Raw / Bronze** | Хранение исходных данных |
| **Silver** | Очистка и нормализация данных |
| **Gold** | Формирование аналитических витрин |
| **Quarantine** | Хранение некорректных записей |

Оркестрация всех этапов обработки осуществляется
с помощью Apache Airflow.

## Запуск проекта

Проект разворачивается локально, без использования Docker.

Подробная пошаговая инструкция:

📖 [Настройка окружения и запуск проекта](docs/setup.md)

После настройки окружения для запуска Airflow достаточно выполнить:

```bash
./start_airflow.sh
```

Веб-интерфейс Apache Airflow: [localhost:8080](http://localhost:8080)