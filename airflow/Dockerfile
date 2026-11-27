FROM apache/airflow:3.4.0-python3.12

# แยก virtualenv ของงาน data ออกจาก Airflow เพื่อไม่ให้ library ตีกัน
USER root
RUN mkdir -p /opt/pipeline-venv && chown airflow:0 /opt/pipeline-venv
USER airflow

COPY airflow/requirements-pipeline.txt /tmp/requirements-pipeline.txt
RUN python -m venv /opt/pipeline-venv \
    && PIP_USER=false /opt/pipeline-venv/bin/pip install --no-cache-dir -r /tmp/requirements-pipeline.txt

# สร้างไว้ก่อน เพื่อให้ named volume ได้สิทธิ์เขียนของ user airflow
RUN mkdir -p /opt/airflow/model-store /opt/airflow/logs
