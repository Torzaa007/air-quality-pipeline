"""การเชื่อมต่อ PostgreSQL (อ่านค่าจาก environment variables)"""
import os
from contextlib import contextmanager

import psycopg2


@contextmanager
def connect():
    """เปิด connection; commit เมื่อสำเร็จ, rollback เมื่อ error, ปิดเสมอ"""
    conn = psycopg2.connect(
        host=os.getenv("WAREHOUSE_HOST", "localhost"),
        port=int(os.getenv("WAREHOUSE_PORT", "5433")),
        dbname=os.getenv("WAREHOUSE_DB", "warehouse"),
        user=os.getenv("WAREHOUSE_USER", "warehouse"),
        password=os.environ["WAREHOUSE_PASSWORD"],
    )
    try:
        with conn:
            yield conn
    finally:
        conn.close()
