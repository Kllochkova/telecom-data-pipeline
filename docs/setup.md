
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
git clone URL_РЕПОЗИТОРИЯ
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

## 7. Создание схем хранилища

Открыть файл:

`sql/01_create_schemas.sql`

Выполнить его содержимое в базе `telecom_db`
под пользователем `telecom_user`.

```sql
CREATE SCHEMA IF NOT EXISTS raw AUTHORIZATION telecom_user;
CREATE SCHEMA IF NOT EXISTS silver AUTHORIZATION telecom_user;
CREATE SCHEMA IF NOT EXISTS gold AUTHORIZATION telecom_user;
```

Проверить результат:

```sql
SELECT
    schema_name,
    schema_owner
FROM information_schema.schemata
WHERE schema_name IN ('raw', 'silver', 'gold')
ORDER BY schema_name;
```

Ожидаемый результат:

| schema_name | schema_owner |
|---|---|
| gold | telecom_user |
| raw | telecom_user |
| silver | telecom_user |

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

## 10. Запуск Airflow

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

## 11. Подключение Airflow к PostgreSQL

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

## 12. Проверка работоспособности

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
инфраструктура готова к разработке ETL pipeline.

## 13. Организация работы с Git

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

## 14. Безопасность

В репозиторий запрещено добавлять:

- пароли и токены;
- файлы .env с реальными параметрами;
- виртуальное окружение .venv/;
- служебные файлы .airflow/;
- локальные настройки IDE.

Соответствующие исключения прописаны в .gitignore.

Airflow standalone используется исключительно
для локальной разработки и демонстрации проекта.

## 15. Чек-лист готовности окружения

- [ ] Репозиторий клонирован.
- [ ] PostgreSQL установлен и запущен.
- [ ] Пользователь telecom_user создан.
- [ ] База telecom_db создана.
- [ ] Подключение через DBeaver работает.
- [ ] Схемы raw, silver, gold созданы.
- [ ] Виртуальное окружение создано.
- [ ] Зависимости установлены.
- [ ] Airflow запускается.
- [ ] Connection telecom_postgres создан.
- [ ] Тестовый DAG завершён успешно.
