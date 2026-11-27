-- แนวโน้ม PM2.5 รายวัน (กราฟเส้น: X = local_date, series = name_th, เพิ่ม goal line 37.5)
select local_date, name_th, avg_pm2_5
from marts.agg_air_quality_daily
where is_complete_day
order by local_date, name_th;
