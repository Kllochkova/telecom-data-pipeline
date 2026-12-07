#!/usr/bin/env bash

set -e

# Переход в корневую папку проекта
cd "$(dirname "$0")"

# Активация виртуального окружения
source .venv/bin/activate

# Настройки Airflow
export AIRFLOW_HOME="$PWD/.airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__API__HOST=127.0.0.1

# Запуск Airflow
airflow standalone