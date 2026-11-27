-- จำนวนวันที่เกินมาตรฐานใน 30 วันล่าสุด (กราฟแท่ง)
select name_th, count(*) filter (where exceeds_standard) as days_over_standard
from marts.agg_air_quality_daily
where is_complete_day
  and local_date >= (now() at time zone 'Asia/Bangkok')::date - 30
group by name_th
order by days_over_standard desc;
