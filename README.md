
# Telecom Data Pipeline

> Командный проект в рамках хакатона **Data Engineer — Telecom Data**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-017CEE?style=flat-square&logo=apacheairflow&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat-square&logo=pandas&logoColor=white)

---

## 🎯 Цель проекта

Разработка воспроизводимого ETL/ELT pipeline для загрузки,
обработки и контроля качества телекоммуникационных данных
с последующим формированием аналитических витрин.

## 📌 Основные задачи

- Загрузка данных из разнородных источников.
- Генерация синтетических телекоммуникационных данных.
- Организация многослойной архитектуры хранения.
- Автоматизация проверок качества данных.
- Обработка некорректных записей в quarantine.
- Формирование аналитических витрин.
- Оркестрация pipeline с помощью Apache Airflow.
- Визуализация и анализ результатов.

## 🛠 Технологический стек

| Технология | Назначение |
|---|---|
| Python | Загрузка и обработка данных |
| PostgreSQL | Хранение данных |
| Apache Airflow | Оркестрация pipeline |
| Pandas | Преобразование и анализ данных |
| SQL | Трансформации и аналитические витрины |
| Matplotlib | Визуализация результатов |
| Git / GitHub | Контроль версий и командная разработка |

## 📂 Структура репозитория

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

## 📊 Источники данных

| Источник | Описание |
|---|---|
| Network KPI | Показатели производительности сети |
| Network Events | События сетевого оборудования |
| Network Infrastructure | Справочник базовых станций |
| External Data | Дополнительные открытые данные |

## 🛡 Data Quality

В pipeline планируется реализовать автоматические проверки:

- Уникальность ключей.
- Полнота данных.
- Допустимые диапазоны KPI.
- Ссылочная целостность.
- Контроль схемы и свежести данных.

Некорректные записи направляются в quarantine
с указанием причины ошибки.

## 🚀 Запуск проекта

Инструкция по установке зависимостей, настройке PostgreSQL
и запуску Apache Airflow будет добавлена после подготовки
окружения.

---

**Data Engineer — Telecom Data | Hackathon 2026**
