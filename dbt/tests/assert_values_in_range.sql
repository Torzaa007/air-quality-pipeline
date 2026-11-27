select *
from {{ ref('fct_air_quality_hourly') }}
where pm2_5 > 1000
   or humidity_pct not between 0 and 100
   or temperature_c not between -10 and 55
