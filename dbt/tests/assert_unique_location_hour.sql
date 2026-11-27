-- test ผ่านเมื่อ query ไม่คืนแถวใดๆ
select location_id, observed_at, count(*) as n
from {{ ref('fct_air_quality_hourly') }}
group by 1, 2
having count(*) > 1
