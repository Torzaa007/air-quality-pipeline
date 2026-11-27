-- ความคลาดเคลื่อนของโมเดลเทียบกับ baseline (ตาราง; ยิ่งต่ำยิ่งดี)
select
    l.name_th,
    round(avg(abs(b.actual_pm2_5 - b.predicted_pm2_5))::numeric, 2) as model_mae,
    round(avg(abs(b.actual_pm2_5 - b.baseline_pm2_5))::numeric, 2)  as baseline_mae,
    count(*) as test_hours
from ml.pm25_backtest as b
join staging.locations as l using (location_id)
group by l.name_th
order by l.name_th;
