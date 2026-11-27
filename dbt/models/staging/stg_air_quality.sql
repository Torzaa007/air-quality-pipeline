select
    location_id,
    observed_at,
    pm2_5,
    pm10,
    nitrogen_dioxide,
    ozone,
    us_aqi,
    loaded_at
from {{ source('raw', 'air_quality') }}
where pm2_5 is null or pm2_5 >= 0
