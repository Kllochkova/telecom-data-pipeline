-- Создание схем хранилища Telecom Data

-- Исходные данные
CREATE SCHEMA IF NOT EXISTS raw;

-- Очищенные и нормализованные данные
CREATE SCHEMA IF NOT EXISTS silver;

-- Аналитические витрины
CREATE SCHEMA IF NOT EXISTS gold;