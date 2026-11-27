-- 1 แถว = 1 สถานที่ x 1 ชั่วโมง
select
    a.location_id,
    l.name_th,
    l.name_en,
    l.latitude,
    l.longitude,
    a.observed_at,
    a.observed_at at time zone 'Asia/Bangkok'           as observed_at_local,
    (a.observed_at at time zone 'Asia/Bangkok')::date   as local_date,
    a.pm2_5,
    a.pm10,
    a.nitrogen_dioxide,
    a.ozone,
    a.us_aqi,
    w.temperature_c,
    w.humidity_pct,
    w.precipitation_mm,
    w.wind_speed_kmh
from {{ ref('stg_air_quality') }} as a
inner join {{ ref('locations') }} as l
    on a.location_id = l.location_id
left join {{ ref('stg_weather') }} as w
    on a.location_id = w.location_id
    and a.observed_at = w.observed_at
