from datetime import datetime, timezone

import pandas as pd

from aq_pipeline.ingest import parse_rows
from aq_pipeline.train import BASE_COLUMNS, build_features, time_split


def sample(hours=24 * 30, location_id=1):
    times = pd.date_range("2026-01-01", periods=hours, freq="h", tz="UTC")
    df = pd.DataFrame({"location_id": location_id, "observed_at": times})
    for column in BASE_COLUMNS:
        df[column] = range(hours)
    return df


def test_parse_rows_drops_future_and_empty_hours():
    payload = {"hourly": {
        "time": ["2026-01-01T00:00", "2026-01-01T01:00", "2026-01-01T02:00"],
        "pm2_5": [10.0, None, 30.0],
    }}
    now = datetime(2026, 1, 1, 1, 30, tzinfo=timezone.utc)
    rows = parse_rows(payload, 7, ["pm2_5"], now=now)
    assert rows == [(7, datetime(2026, 1, 1, tzinfo=timezone.utc), 10.0)]


def test_lag_and_target_use_real_hours_even_with_gaps():
    df = sample(100).drop(index=[40])
    out = build_features(df).set_index("observed_at")
    row = out.loc[pd.Timestamp("2026-01-03T12:00Z")]  # ชั่วโมงที่ 60
    assert row["pm2_5_lag_24h"] == 36
    assert row["target"] == 84


def test_features_do_not_see_the_future():
    original = sample(100)
    changed = original.copy()
    changed.loc[51:, BASE_COLUMNS] = 9999
    columns = ["pm2_5_lag_1h", "pm2_5_mean_24h", "pm2_5_max_24h"]
    pd.testing.assert_frame_equal(
        build_features(original).loc[:50, columns], build_features(changed).loc[:50, columns]
    )


def test_time_split_has_no_overlap():
    labelled = build_features(sample()).dropna(subset=["target"])
    train, test = time_split(labelled, test_days=7)
    assert train["forecast_for"].max() < test["observed_at"].min()
