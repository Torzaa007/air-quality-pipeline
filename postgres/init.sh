#!/bin/bash
# รันอัตโนมัติ "ครั้งแรกครั้งเดียว" ตอนสร้าง volume ของ PostgreSQL
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v airflow_pw="$AIRFLOW_DB_PASSWORD" \
  -v metabase_pw="$METABASE_DB_PASSWORD" \
  -v reader_pw="$BI_READER_PASSWORD" <<'SQL'
-- ฐานข้อมูลภายในของ Airflow และ Metabase (แยกจากคลังข้อมูล)
CREATE ROLE airflow LOGIN PASSWORD :'airflow_pw';
CREATE DATABASE airflow OWNER airflow;

CREATE ROLE metabase LOGIN PASSWORD :'metabase_pw';
CREATE DATABASE metabase OWNER metabase;

-- user อ่านอย่างเดียว ให้ Metabase ใช้ดึงข้อมูลทำ dashboard
CREATE ROLE bi_reader LOGIN PASSWORD :'reader_pw';
GRANT CONNECT ON DATABASE warehouse TO bi_reader;

-- ตารางและ schema ที่ pipeline สร้างในอนาคต ให้ bi_reader อ่านได้
ALTER DEFAULT PRIVILEGES GRANT USAGE ON SCHEMAS TO bi_reader;
ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO bi_reader;
SQL
