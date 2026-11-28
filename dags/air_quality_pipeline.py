"""DAG หลัก: ดึงข้อมูล -> แปลงด้วย dbt -> เทรนโมเดลและพยากรณ์ PM2.5"""
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

VENV = "/opt/pipeline-venv/bin"
PIPELINE_ENV = "cd /opt/project/pipeline && "
DBT = (
    f"{VENV}/dbt build --project-dir /opt/project/dbt --profiles-dir /opt/project/dbt "
    "--target-path /tmp/dbt-target --log-path /tmp/dbt-logs "
    "--no-partial-parse"  # ไม่ใช้ cache เพื่อกัน cache เสีย ช้าลงประมาณ 1 วินาที
)

with DAG(
    dag_id="air_quality_pipeline",
    description="Open-Meteo -> PostgreSQL -> dbt -> scikit-learn",
    schedule="15 */3 * * *",  # ทุก 3 ชั่วโมง นาทีที่ 15
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Bangkok"),
    catchup=False,  # ingest เติมข้อมูลย้อนหลังเองอยู่แล้ว
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["portfolio", "air-quality"],
) as dag:
    ingest = BashOperator(
        task_id="ingest_open_meteo",
        bash_command=PIPELINE_ENV + f"{VENV}/python -m aq_pipeline.ingest",
    )

    transform = BashOperator(
        task_id="dbt_build",  # seed + run + test ตามลำดับ dependency
        bash_command=DBT,
    )

    forecast = BashOperator(
        task_id="train_and_forecast",
        bash_command=PIPELINE_ENV + f"{VENV}/python -m aq_pipeline.train",
    )

    ingest >> transform >> forecast
