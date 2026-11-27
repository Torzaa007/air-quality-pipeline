"""Extract + Load: ดึงข้อมูลรายชั่วโมงจาก Open-Meteo ลง schema raw

- โหลดซ้ำได้ไม่เกิดข้อมูลซ้ำ (upsert ด้วย primary key)
- ครั้งแรกดึงย้อนหลัง 92 วัน ครั้งต่อไปดึงเฉพาะช่วงที่ขาด
- เก็บเฉพาะชั่วโมงที่ผ่านมาแล้ว (API ส่งค่าพยากรณ์อนาคตมาด้วย)
"""
import csv
import logging
import math
from datetime import datetime, timezone
from pathlib import Path

import requests
from psycopg2 import sql
from psycopg2.extras import execute_values
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from aq_pipeline.db import connect

log = logging.getLogger(__name__)

LOCATIONS_CSV = Path(__file__).resolve().parents[2] / "dbt" / "seeds" / "locations.csv"
MAX_PAST_DAYS = 92  # เพดานของ API

SOURCES = {
    "air_quality": {
        "url": "https://air-quality-api.open-meteo.com/v1/air-quality",
        "columns": ["pm2_5", "pm10", "nitrogen_dioxide", "ozone", "us_aqi"],
    },
    "weather": {
        "url": "https://api.open-meteo.com/v1/forecast",
        "columns": ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"],
    },
}


def read_locations(path=LOCATIONS_CSV):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def make_session():
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch(session, source, location, past_days):
    spec = SOURCES[source]
    response = session.get(
        spec["url"],
        params={
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "hourly": ",".join(spec["columns"]),
            "past_days": past_days,
            "forecast_days": 1,
            "timezone": "UTC",
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def parse_rows(payload, location_id, columns, now=None):
    """แปลง JSON แบบคอลัมน์ของ API เป็นแถว พร้อมตัดชั่วโมงอนาคตและแถวที่ว่างทั้งหมด"""
    now = now or datetime.now(timezone.utc)
    hourly = payload["hourly"]
    rows = []
    for i, text in enumerate(hourly["time"]):
        observed_at = datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
        if observed_at > now:
            continue
        values = [hourly[column][i] for column in columns]
        if all(v is None for v in values):
            continue
        rows.append((location_id, observed_at, *values))
    return rows


def ensure_tables(cur):
    cur.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for table, spec in SOURCES.items():
        value_columns = sql.SQL(", ").join(
            sql.SQL("{} double precision").format(sql.Identifier(c)) for c in spec["columns"]
        )
        cur.execute(
            sql.SQL(
                "CREATE TABLE IF NOT EXISTS raw.{} ("
                " location_id integer NOT NULL,"
                " observed_at timestamptz NOT NULL,"
                " {},"
                " loaded_at timestamptz NOT NULL DEFAULT now(),"
                " PRIMARY KEY (location_id, observed_at))"
            ).format(sql.Identifier(table), value_columns)
        )


def days_to_fetch(cur, table, location_id, now=None):
    """จำนวนวันย้อนหลังที่ต้องดึง = ช่องว่างตั้งแต่ข้อมูลล่าสุด + เผื่อ 2 วัน"""
    now = now or datetime.now(timezone.utc)
    cur.execute(
        sql.SQL("SELECT max(observed_at) FROM raw.{} WHERE location_id = %s").format(
            sql.Identifier(table)
        ),
        (location_id,),
    )
    latest = cur.fetchone()[0]
    if latest is None:
        return MAX_PAST_DAYS
    gap = math.ceil((now - latest).total_seconds() / 86400)
    return min(max(gap, 0) + 2, MAX_PAST_DAYS)


def upsert(cur, table, columns, rows):
    all_columns = ["location_id", "observed_at", *columns]
    query = sql.SQL(
        "INSERT INTO raw.{table} ({cols}) VALUES %s "
        "ON CONFLICT (location_id, observed_at) DO UPDATE SET {updates}, loaded_at = now()"
    ).format(
        table=sql.Identifier(table),
        cols=sql.SQL(", ").join(map(sql.Identifier, all_columns)),
        updates=sql.SQL(", ").join(
            sql.SQL("{c} = EXCLUDED.{c}").format(c=sql.Identifier(c)) for c in columns
        ),
    )
    execute_values(cur, query.as_string(cur), rows, page_size=1000)


def run(session=None):
    session = session or make_session()
    locations = read_locations()
    with connect() as conn, conn.cursor() as cur:
        ensure_tables(cur)
        for location in locations:
            location_id = int(location["location_id"])
            for table, spec in SOURCES.items():
                past_days = days_to_fetch(cur, table, location_id)
                payload = fetch(session, table, location, past_days)
                rows = parse_rows(payload, location_id, spec["columns"])
                if not rows:
                    raise RuntimeError(f"ไม่มีข้อมูล {table} ของ {location['name_en']}")
                upsert(cur, table, spec["columns"], rows)
                log.info("%s %s: %d rows (past_days=%d)",
                         table, location["name_en"], len(rows), past_days)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run()
