-- 1 แถว = 1 สถานที่ x 1 วัน (เวลาไทย)
-- เกณฑ์ PM2.5 เฉลี่ย 24 ชม. ของกรมควบคุมมลพิษ: มาตรฐาน 37.5 ug/m3
with daily as (
    select
        location_id,
        name_th,
        name_en,
        local_date,
        count(pm2_5)                          as hours_with_data,
        round(avg(pm2_5)::numeric, 1)         as avg_pm2_5,
        round(max(pm2_5)::numeric, 1)         as max_pm2_5,
        round(avg(temperature_c)::numeric, 1) as avg_temperature_c,
        round(avg(humidity_pct)::numeric, 1)  as avg_humidity_pct,
        round(sum(precipitation_mm)::numeric, 1) as total_precipitation_mm,
        round(avg(wind_speed_kmh)::numeric, 1)   as avg_wind_speed_kmh
    from {{ ref('fct_air_quality_hourly') }}
    group by 1, 2, 3, 4
)

select
    *,
    hours_with_data >= 18 as is_complete_day,
    case
        when avg_pm2_5 is null  then null
        when avg_pm2_5 <= 15.0  then '1 ดีมาก'
        when avg_pm2_5 <= 25.0  then '2 ดี'
        when avg_pm2_5 <= 37.5  then '3 ปานกลาง'
        when avg_pm2_5 <= 75.0  then '4 เริ่มมีผลกระทบต่อสุขภาพ'
        else '5 มีผลกระทบต่อสุขภาพ'
    end as air_quality_level,
    avg_pm2_5 > 37.5 as exceeds_standard
from daily
