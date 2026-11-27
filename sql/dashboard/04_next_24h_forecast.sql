-- พยากรณ์ 24 ชั่วโมงข้างหน้า (กราฟเส้น: X = forecast_time, series = name_th)
select
    f.forecast_for at time zone 'Asia/Bangkok' as forecast_time,
    l.name_th,
    round(f.predicted_pm2_5::numeric, 1) as predicted_pm2_5
from ml.pm25_forecast as f
join staging.locations as l using (location_id)
where f.forecast_for > now()
  and f.forecast_for <= now() + interval '24 hours'
order by forecast_time, l.name_th;
