-- ค่า PM2.5 ล่าสุดของแต่ละเมือง (กราฟแท่ง: X = name_th, Y = pm2_5)
select distinct on (location_id)
    name_th, round(pm2_5::numeric, 1) as pm2_5, observed_at_local
from marts.fct_air_quality_hourly
where pm2_5 is not null
order by location_id, observed_at desc;
