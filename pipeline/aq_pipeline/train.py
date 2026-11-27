"""Machine Learning: พยากรณ์ PM2.5 ล่วงหน้า 24 ชั่วโมง

ขั้นตอน
1. อ่าน marts.fct_air_quality_hourly
2. สร้าง feature จากข้อมูลที่ "รู้แล้ว ณ เวลาพยากรณ์" เท่านั้น
3. วัดผลด้วยการแบ่งตามเวลา (14 วันสุดท้ายเป็นชุดทดสอบ) เทียบกับ baseline
4. เทรนใหม่ด้วยข้อมูลทั้งหมด แล้วพยากรณ์ 24 ชั่วโมงข้างหน้า
"""
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from psycopg2.extras import execute_values
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error

from aq_pipeline.db import connect

log = logging.getLogger(__name__)

HORIZON = 24  # ชั่วโมง
TEST_DAYS = 14
MIN_TRAIN_ROWS = 500
BASE_COLUMNS = ["pm2_5", "temperature_c", "humidity_pct", "precipitation_mm", "wind_speed_kmh"]
FEATURES = [
    "location_id", *BASE_COLUMNS,
    "pm2_5_lag_1h", "pm2_5_lag_3h", "pm2_5_lag_24h",
    "pm2_5_mean_24h", "pm2_5_max_24h",
    "target_hour", "target_dayofweek",
]


def build_features(df):
    """สร้าง feature แยกตามสถานที่ บนแกนเวลารายชั่วโมงที่ต่อเนื่อง

    การเติมชั่วโมงที่หายก่อนทำ shift ทำให้ lag 24h หมายถึง 24 ชั่วโมงจริง
    ไม่ใช่ 24 แถว
    """
    frames = []
    for location_id, group in df.groupby("location_id"):
        g = group.set_index("observed_at").sort_index()
        g = g[BASE_COLUMNS].astype(float).asfreq("h")
        g["location_id"] = location_id
        for lag in (1, 3, 24):
            g[f"pm2_5_lag_{lag}h"] = g["pm2_5"].shift(lag)
        window = g["pm2_5"].rolling(24, min_periods=12)
        g["pm2_5_mean_24h"] = window.mean()
        g["pm2_5_max_24h"] = window.max()
        g["forecast_for"] = g.index + pd.Timedelta(hours=HORIZON)
        local = g["forecast_for"].dt.tz_convert("Asia/Bangkok")
        g["target_hour"] = local.dt.hour
        g["target_dayofweek"] = local.dt.dayofweek
        g["target"] = g["pm2_5"].shift(-HORIZON)  # ค่าจริงอีก 24 ชม. (คำตอบ)
        frames.append(g.reset_index())
    return pd.concat(frames, ignore_index=True)


def time_split(labelled, test_days=TEST_DAYS):
    """แบ่งตามเวลา โดยคำตอบของชุด train ต้องเกิดก่อนช่วง test ทั้งหมด"""
    cutoff = labelled["observed_at"].max() - pd.Timedelta(days=test_days)
    train = labelled[labelled["forecast_for"] <= cutoff]
    test = labelled[labelled["observed_at"] > cutoff]
    return train, test


def new_model():
    return HistGradientBoostingRegressor(
        loss="absolute_error", learning_rate=0.05, max_iter=300,
        min_samples_leaf=50, categorical_features=[FEATURES.index("location_id")],
        random_state=42,
    )


def load_data(conn):
    columns = ["location_id", "observed_at", *BASE_COLUMNS]
    with conn.cursor() as cur:
        cur.execute(f"SELECT {', '.join(columns)} FROM marts.fct_air_quality_hourly")
        df = pd.DataFrame(cur.fetchall(), columns=columns)
    df["observed_at"] = pd.to_datetime(df["observed_at"], utc=True)
    return df


def ensure_tables(cur):
    cur.execute("""
        CREATE SCHEMA IF NOT EXISTS ml;
        CREATE TABLE IF NOT EXISTS ml.pm25_forecast (
            location_id integer NOT NULL,
            forecast_for timestamptz NOT NULL,
            based_on timestamptz NOT NULL,
            predicted_pm2_5 double precision NOT NULL,
            trained_at timestamptz NOT NULL,
            PRIMARY KEY (location_id, forecast_for)
        );
        CREATE TABLE IF NOT EXISTS ml.pm25_backtest (
            location_id integer NOT NULL,
            forecast_for timestamptz NOT NULL,
            actual_pm2_5 double precision NOT NULL,
            predicted_pm2_5 double precision NOT NULL,
            baseline_pm2_5 double precision NOT NULL,
            trained_at timestamptz NOT NULL
        );
        CREATE TABLE IF NOT EXISTS ml.model_metrics (
            trained_at timestamptz PRIMARY KEY,
            train_rows integer NOT NULL,
            test_rows integer NOT NULL,
            model_mae double precision NOT NULL,
            baseline_mae double precision NOT NULL
        );
    """)


def run():
    trained_at = datetime.now(timezone.utc)
    with connect() as conn:
        data = build_features(load_data(conn))

    labelled = data.dropna(subset=["target", "pm2_5"])
    train, test = time_split(labelled)
    if len(train) < MIN_TRAIN_ROWS or test.empty:
        raise RuntimeError(f"ข้อมูลไม่พอสำหรับเทรน (train={len(train)}, test={len(test)})")

    # --- ประเมินผล ---
    predicted = new_model().fit(train[FEATURES], train["target"]).predict(test[FEATURES]).clip(0)
    model_mae = float(mean_absolute_error(test["target"], predicted))
    # baseline: "พรุ่งนี้ชั่วโมงเดียวกัน ค่าเท่ากับตอนนี้"
    baseline_mae = float(mean_absolute_error(test["target"], test["pm2_5"]))
    log.info("MAE model=%.2f baseline=%.2f (ug/m3)", model_mae, baseline_mae)
    if model_mae >= baseline_mae:
        log.warning("โมเดลยังไม่ดีกว่า baseline - ควรปรับ feature หรือเพิ่มข้อมูล")

    # --- เทรนด้วยข้อมูลทั้งหมด แล้วพยากรณ์อนาคต ---
    final_model = new_model().fit(labelled[FEATURES], labelled["target"])
    recent = data.dropna(subset=["pm2_5"])
    latest = recent.groupby("location_id")["observed_at"].transform("max")
    future = recent[recent["observed_at"] > latest - pd.Timedelta(hours=HORIZON)].copy()
    future["predicted"] = final_model.predict(future[FEATURES]).clip(0)
    future = future[future["forecast_for"] > trained_at]

    forecast_rows = [
        (int(r.location_id), r.forecast_for.to_pydatetime(),
         r.observed_at.to_pydatetime(), float(r.predicted), trained_at)
        for r in future.itertuples()
    ]
    backtest_rows = [
        (int(r.location_id), r.forecast_for.to_pydatetime(), float(r.target),
         float(p), float(r.pm2_5), trained_at)
        for r, p in zip(test.itertuples(), predicted)
    ]

    with connect() as conn, conn.cursor() as cur:
        ensure_tables(cur)
        if forecast_rows:
            execute_values(cur, """
                INSERT INTO ml.pm25_forecast VALUES %s
                ON CONFLICT (location_id, forecast_for) DO UPDATE SET
                    based_on = EXCLUDED.based_on,
                    predicted_pm2_5 = EXCLUDED.predicted_pm2_5,
                    trained_at = EXCLUDED.trained_at
            """, forecast_rows)
        else:
            log.warning("ข้อมูลล่าสุดเก่าเกิน 24 ชม. จึงไม่มีชั่วโมงอนาคตให้พยากรณ์")
        cur.execute("TRUNCATE ml.pm25_backtest")  # เก็บเฉพาะผลทดสอบรอบล่าสุด
        execute_values(cur, "INSERT INTO ml.pm25_backtest VALUES %s", backtest_rows)
        cur.execute(
            "INSERT INTO ml.model_metrics VALUES (%s, %s, %s, %s, %s)",
            (trained_at, len(train), len(test), model_mae, baseline_mae),
        )

    model_dir = Path(os.getenv("MODEL_DIR", "/opt/airflow/model-store"))
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_model, model_dir / "pm25_model.joblib")
    log.info("saved %d forecast rows", len(forecast_rows))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run()
