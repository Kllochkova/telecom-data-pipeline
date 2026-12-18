
# Настройка окружения Telecom Data Pipeline

Инструкция по локальному развёртыванию проекта для участников команды.

## 1. Технологический стек

| Компонент | Версия |
|---|---|
| Python | 3.14 |
| PostgreSQL | 16 |
| Apache Airflow | 3.4.0 |
| SQL-клиент | DBeaver / DataGrip |
| IDE | PyCharm / VS Code |
| Система контроля версий | Git / GitHub |

Проект разворачивается локально, без Docker.

> Каждый участник использует собственную локальную базу
> данных и собственный экземпляр Airflow.

## 2. Требования к операционной системе

- **macOS** - установка через Homebrew и pip.
- **Linux** - установка через пакетный менеджер и pip.
- **Windows** - рекомендуется использовать WSL2 с Ubuntu.

Для Windows необходимо выполнить в PowerShell
от имени администратора:

```powershell
wsl --install
```

После установки и перезагрузки дальнейшие команды
выполняются в терминале Ubuntu.

PostgreSQL, Python и Airflow рекомендуется устанавливать
внутри одной среды WSL2.

## 3. Клонирование репозитория

Принять приглашение в общий репозиторий GitHub.

Скопировать HTTPS-ссылку репозитория и выполнить:

```bash
git clone https://github.com/Kllochkova/telecom-data-pipeline.git
cd telecom-data-pipeline
```

Открыть проект в PyCharm или VS Code.

Проверить подключение к GitHub:

```bash
git remote -v
git status
```

## 4. Установка PostgreSQL

### macOS

При наличии Homebrew выполнить:

```bash
brew install postgresql@16
```

Добавить PostgreSQL в PATH:

```bash
echo 'export PATH="$(brew --prefix postgresql@16)/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

Запустить сервер:

```bash
brew services start postgresql@16
```

### Ubuntu / WSL2

```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo service postgresql start
```

Пакетный менеджер может установить другую версию PostgreSQL.
Для полного совпадения окружения рекомендуется PostgreSQL 16.

### Проверка установки

```bash
psql --version
pg_isready
```

Ожидаемый результат:

```text
/tmp:5432 - accepting connections
```

## 5. Создание пользователя и базы данных

### Административное подключение

На macOS при установке через Homebrew административным
пользователем обычно является имя пользователя компьютера.

Подключение через терминал:

```bash
psql postgres
```

На Ubuntu / WSL2:

```bash
sudo -u postgres psql
```

Создать пользователя:

```sql
CREATE USER telecom_user;
```

Установить пароль:

```sql
\password telecom_user
```

Создать базу данных:

```sql
CREATE DATABASE telecom_db
    OWNER telecom_user;
```

Выйти из PostgreSQL:

```sql
\q
```

> Каждый участник самостоятельно задаёт пароль.
> Пароли не публикуются в GitHub.

## 6. Подключение через DBeaver

Создать новое подключение PostgreSQL.

| Параметр | Значение |
|---|---|
| Connection name | Telecom Data |
| Host | localhost |
| Port | 5432 |
| Database | telecom_db |
| Username | telecom_user |
| Password | Локальный пароль пользователя |

Нажать **Test Connection**, затем **Finish**.

Если потребуется, скачать JDBC-драйвер PostgreSQL.

Проверить подключение:

```sql
SELECT
    version(),
    current_database(),
    current_user;
```

Ожидаемые значения:

- Database: `telecom_db`
- User: `telecom_user`

## 7. Схемы хранилища

В проекте используется многослойная архитектура хранения:

| Схема | Назначение |
|---|---|
| raw | Хранение исходных данных |
| silver | Очищенные и нормализованные данные |
| gold | Аналитические витрины |
| quarantine | Некорректные записи и причины ошибок |

Создание схем, таблиц и представлений выполняется
автоматически после настройки виртуального окружения,
установки зависимостей и настройки подключения к PostgreSQL.

SQL-скрипты находятся в директории `sql/`.

Подробное описание структуры хранилища:

[Модель хранения данных](data_model.md)

## 8. Создание виртуального окружения Python

Все дальнейшие команды выполняются
в корневой директории проекта.

Проверить версию Python:

```bash
python3 --version
```

Рекомендуемая версия — Python 3.14.

Создать виртуальное окружение:

```bash
python3 -m venv .venv
```

Активировать его:

```bash
source .venv/bin/activate
```

Обновить pip:

```bash
python -m pip install --upgrade pip
```

Проверить окружение:

```bash
python --version
which python
pip --version
```

## 9. Установка Apache Airflow

Для воспроизводимой установки используются
фиксированные зависимости Apache Airflow.

```bash
AIRFLOW_VERSION=3.4.0
PYTHON_VERSION=$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')

CONSTRAINT_URL="https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

python -m pip install -r requirements.txt \
    --constraint "$CONSTRAINT_URL"
```

Проверить установку:

```bash
airflow version
pip check
```

Ожидаемый результат:

```text
3.4.0
No broken requirements found.
```
## 10. Инициализация хранилища и подготовка данных

### Настройка подключения к PostgreSQL

Создать файл `.env` на основе шаблона:

```bash
cp .env.example .env
```

Указать параметры подключения к локальной базе данных:

```env
PGHOST=localhost
PGPORT=5432
PGDATABASE=telecom_db
PGUSER=telecom_user
PGPASSWORD=YOUR_PASSWORD
```

Вместо `YOUR_PASSWORD` указать пароль пользователя PostgreSQL.

Файл `.env` не публикуется в GitHub.

### Инициализация хранилища

```bash
python src/load_raw.py --init
```

Команда выполняет SQL-скрипты создания схем,
таблиц и представлений.

Проверить созданные схемы:

```sql
SELECT
    schema_name,
    schema_owner
FROM information_schema.schemata
WHERE schema_name IN ('raw', 'silver', 'gold', 'quarantine')
ORDER BY schema_name;
```

### Генерация данных

```bash
python src/main.py
```

Выполняется генерация синтетических данных,
формирование ежедневных выгрузок
и внедрение тестовых ошибок.

Ежедневные файлы сохраняются в директории `data/daily/`.

### Загрузка справочников

```bash
python src/load_raw.py --reference &&
python src/raw_to_silver.py --reference
```

Загружаются справочник базовых станций,
исторические погодные данные и производственный календарь.

### Ручной запуск за один день

Для проверки pipeline без использования Airflow можно выполнить:

```bash
python src/load_raw.py --date 2025-01-05 &&
python src/data_quality.py --date 2025-01-05 &&
python src/raw_to_silver.py --date 2025-01-05 &&
python src/build_gold.py --date 2025-01-05
```

### Ручной запуск за весь период

```bash
python src/load_raw.py --all &&
python src/data_quality.py --all &&
python src/raw_to_silver.py --all &&
python src/build_gold.py --all
```

Результаты проверок качества KPI сохраняются в файле:

`reports/data_quality_report.csv`

Некорректные записи сохраняются в таблице:

`quarantine.records`

Очищенные данные доступны в таблицах слоя Silver.

Аналитические данные доступны в представлениях:

- `gold.v_region_daily`
- `gold.v_hourly_profile`

Представления Gold автоматически отражают актуальные данные Silver.
Модуль `src/build_gold.py` выполняет проверку их корректности.

Ручной запуск является альтернативой запуску через Airflow.
Для основной демонстрации проекта используется Apache Airflow.

## 11. Запуск Airflow

В корневой папке проекта выполнить:

```bash
chmod +x start_airflow.sh
./start_airflow.sh
```

Скрипт автоматически:

- активирует виртуальное окружение;
- настраивает AIRFLOW_HOME;
- указывает директорию dags/;
- отключает демонстрационные DAG;
- запускает Airflow standalone.

После появления сообщения:

```text
Airflow is ready
```

Открыть в браузере:

http://localhost:8080

Логин: `admin`.

Пароль генерируется при первом запуске
и отображается в терминале.

Также пароль можно найти в локальном файле:

`.airflow/simple_auth_manager_passwords.json.generated`

Для остановки Airflow используется Ctrl + C.

## 12. Подключение Airflow к PostgreSQL

В веб-интерфейсе Airflow открыть:

**Admin → Connections → Add Connection**

Заполнить параметры:

| Параметр | Значение |
|---|---|
| Connection ID | telecom_postgres |
| Connection Type | Postgres |
| Description | Telecom Data Warehouse |
| Host | localhost |
| Database / Schema | telecom_db |
| Login | telecom_user |
| Password | Локальный пароль PostgreSQL |
| Port | 5432 |

Сохранить подключение.

> Connection ID должен быть одинаковым у всех
> участников команды.

### Дополнительное тестовое окружение

При необходимости можно создать отдельную базу для тестирования:

```sql
CREATE DATABASE telecom_db_test OWNER telecom_user;
```

Команда выполняется под административным пользователем PostgreSQL.

Инициализация тестового хранилища и загрузка справочников:

```bash
PGDATABASE=telecom_db_test python src/load_raw.py --init

PGDATABASE=telecom_db_test python src/load_raw.py --reference &&
PGDATABASE=telecom_db_test python src/raw_to_silver.py --reference
```

В Airflow необходимо создать дополнительное подключение
`telecom_postgres_test` с теми же параметрами,
что и у основного подключения, указав базу `telecom_db_test`.

Создание тестового окружения не является обязательным
для запуска проекта.

## 13. Проверка работоспособности

В разделе Dags найти:

`test_postgres_connection`

Активировать DAG и запустить через Trigger DAG.

DAG содержит две последовательные задачи:

```mermaid
flowchart LR
    A[check_database] --> B[check_schemas]
```

Обе задачи должны завершиться со статусом Success.

Ожидаемый результат в логах:

```text
Database: telecom_db
User: telecom_user
Schemas: ['gold', 'raw', 'silver']
All required schemas exist
```

После успешного выполнения тестового DAG
инфраструктура готова к запуску основного pipeline.


## 14. Запуск основного pipeline через Airflow

Основной DAG:

`telecom_pipeline`

Реализация:

`dags/telecom_pipeline.py`

Перед запуском необходимо:

- Инициализировать хранилище.
- Сгенерировать ежедневные выгрузки.
- Загрузить справочники.
- Настроить подключение Airflow к PostgreSQL.

### Последовательность задач

```mermaid
flowchart TD
    A[check_source_files] --> B[load_raw_data]
    B --> C[check_data_quality]
    C --> D[build_silver]
    D --> E[build_gold]
    E --> F[save_dq_report]
```

### Ручной запуск за выбранную дату

В веб-интерфейсе Airflow открыть DAG `telecom_pipeline`,
активировать его и нажать Trigger DAG.

Указать параметры запуска:

| Параметр | Значение |
|---|---|
| Logical Date | 2025-01-05T12:00:00+00:00 |
| load_date | 2025-01-05 |
| postgres_conn_id | telecom_postgres |

Для запуска на тестовой базе выбрать `telecom_postgres_test`.

> Pipeline предназначен для обработки исторических данных
> за январь 2025 года. При ручном запуске необходимо
> указывать логическую дату в пределах поддерживаемого периода,
> а не текущую календарную дату.

Все шесть задач должны завершиться со статусом Success.

### Историческая загрузка за весь январь

Оставить Airflow запущенным и открыть дополнительное
окно терминала в корневой директории проекта.

Активировать виртуальное окружение и настроить переменные:

```bash
source .venv/bin/activate

export AIRFLOW_HOME="$PWD/.airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
```

Предварительная проверка дат исторической загрузки:

```bash
airflow backfill create \
    --dag-id telecom_pipeline \
    --from-date 2025-01-01 \
    --to-date 2025-01-31 \
    --max-active-runs 1 \
    --reprocess-behavior completed \
    --dag-run-conf '{"postgres_conn_id":"telecom_postgres"}' \
    --dry-run
```

В результате должны отображаться 31 логическая дата.

Для выполнения исторической загрузки:

```bash
airflow backfill create \
    --dag-id telecom_pipeline \
    --from-date 2025-01-01 \
    --to-date 2025-01-31 \
    --max-active-runs 1 \
    --reprocess-behavior completed \
    --dag-run-conf '{"postgres_conn_id":"telecom_postgres"}'
```

Параметр `--max-active-runs 1` обеспечивает последовательную
обработку ежедневных выгрузок.

Параметр `--reprocess-behavior completed` разрешает повторную
обработку ранее завершённых запусков.

Для исторической загрузки на тестовой базе заменить
`telecom_postgres` на `telecom_postgres_test`.

### Проверка результатов

После выполнения pipeline данные доступны в PostgreSQL.

Количество измерений в Silver:

```sql
SELECT COUNT(*)
FROM silver.network_kpi;
```

Проверка региональной витрины:

```sql
SELECT
    COUNT(*) AS groups_count,
    SUM(kpi_rows) AS measurements
FROM gold.v_region_daily;
```

Проверка почасовой витрины:

```sql
SELECT
    COUNT(*) AS groups_count,
    SUM(kpi_rows) AS measurements
FROM gold.v_hourly_profile;
```

Дополнительная проверка согласованности витрин:

```bash
python src/build_gold.py --all
```

Для проверки тестовой базы:

```bash
PGDATABASE=telecom_db_test python src/build_gold.py --all
```

### Отчёты о качестве данных

После каждого успешного запуска основного DAG
формируется ежедневный CSV-отчёт:

`reports/daily/dq_YYYY-MM-DD.csv`

Отчёты содержат статистику проверок качества KPI.

Подробные причины отклонения записей доступны
в таблице `quarantine.records`.

### Формирование графиков

После завершения исторической загрузки выполнить:

```bash
python src/visualize_gold.py --month 2025-01
```

Для формирования графиков на основе тестовой базы:

```bash
PGDATABASE=telecom_db_test python src/visualize_gold.py --month 2025-01
```

Результаты сохраняются в файлах:

- `reports/region_daily.png` — динамика перегрузки сети 4G и 5G.
- `reports/hourly_4g.png` — почасовая загрузка радиоресурсов 4G.

Параметр `--month` ограничивает период первого графика.
Почасовой график строится по всему загруженному периоду.


## 15. Автоматические интеграционные тесты Gold

Для проверки аналитических витрин используются
интеграционные тесты:

`tests/check_gold.py`

Тесты проверяют:

- Корректность региональной агрегации.
- Корректность почасовой агрегации.
- Повторную обработку данных.
- Изменение и удаление запоздавших записей.
- Обнаружение расхождений между Silver и Gold.

Для выполнения тестов необходимо создать отдельную пустую
базу данных под административным пользователем PostgreSQL:

```sql
CREATE DATABASE telecom_gold_empty OWNER telecom_user;
```

Запуск тестов:

```bash
python tests/check_gold.py --database telecom_gold_empty
```

Ожидаемый результат:

```text
Ran 5 tests

OK
```

Тесты самостоятельно создают необходимые объекты
и откатывают изменения после выполнения.

> Не следует предварительно инициализировать тестовую базу:
> тесты требуют отсутствия схем Silver и Gold.


## 16. Организация работы с Git

Перед началом работы необходимо получить
актуальную версию проекта:

```bash
git checkout main
git pull origin main
```

Создать собственную рабочую ветку:

```bash
git checkout -b feature/your-task
```

После внесения изменений:

```bash
git add .
git commit -m "Describe your changes"
git push -u origin feature/your-task
```

Объединение изменений с main производится
через Pull Request.

## 17. Безопасность

В репозиторий запрещено добавлять:

- пароли и токены;
- файлы .env с реальными параметрами;
- виртуальное окружение .venv/;
- служебные файлы .airflow/;
- локальные настройки IDE.

Соответствующие исключения прописаны в .gitignore.

Airflow standalone используется исключительно
для локальной разработки и демонстрации проекта.

## 18. Чек-лист готовности окружения

### Инфраструктура

- [ ] Репозиторий клонирован.
- [ ] PostgreSQL установлен и запущен.
- [ ] Пользователь telecom_user создан.
- [ ] База telecom_db создана.
- [ ] Подключение через DBeaver работает.
- [ ] Виртуальное окружение создано.
- [ ] Зависимости установлены.
- [ ] Файл .env настроен.

### Подготовка данных

- [ ] Хранилище инициализировано.
- [ ] Схемы raw, silver, gold, quarantine созданы.
- [ ] Синтетические данные сгенерированы.
- [ ] Ежедневные выгрузки сформированы.
- [ ] Справочники загружены.

### Оркестрация

- [ ] Airflow запускается.
- [ ] Подключение telecom_postgres создано.
- [ ] Тестовый DAG завершён успешно.
- [ ] Основной DAG telecom_pipeline доступен.
- [ ] Все шесть задач основного DAG завершены успешно.
- [ ] Историческая загрузка за январь выполнена.

### Проверка результатов

- [ ] DQ-отчёты сформированы.
- [ ] Записи с ошибками доступны в Quarantine.
- [ ] Аналитические витрины Gold доступны.
- [ ] Согласованность Silver и Gold проверена.
- [ ] Аналитические графики сформированы.

### Дополнительные проверки (опционально)

- [ ] Ручной запуск Python-скриптов выполнен успешно.
- [ ] Отдельная тестовая база настроена.
- [ ] Автоматические интеграционные тесты Gold пройдены.
