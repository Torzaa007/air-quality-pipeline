# คู่มือเรียนรู้ทีละขั้น

ทำตาม README จนระบบเปิดได้ก่อน แล้วลองรันแต่ละขั้นด้วยมือเพื่อดูว่าเกิดอะไรขึ้น

คำสั่ง psql ที่ใช้ตลอดคู่มือ (ออกด้วย `\q`):

```bash
docker compose exec postgres psql -U warehouse -d warehouse
```

## ขั้น 1: Extract + Load (`pipeline/aq_pipeline/ingest.py`)

```bash
docker compose exec airflow bash -c "cd /opt/project/pipeline && /opt/pipeline-venv/bin/python -m aq_pipeline.ingest"
```

อ่านโค้ดตามลำดับ `run` > `days_to_fetch` > `fetch` > `parse_rows` > `upsert`

```sql
select location_id, count(*), min(observed_at), max(observed_at)
from raw.air_quality group by 1 order by 1;
```

**แนวคิด**
- เก็บข้อมูลดิบให้ใกล้ต้นฉบับ การคำนวณไปทำใน dbt
- รันคำสั่งซ้ำแล้วจำนวนแถวไม่บวม เพราะ `ON CONFLICT ... DO UPDATE`
- API ส่งชั่วโมงอนาคต (ค่าพยากรณ์) มาด้วย ถ้าไม่ตัดออก โมเดลจะเรียนจากค่าที่ยังไม่เกิด

**แบบฝึกหัด:** เพิ่มเมืองใน `dbt/seeds/locations.csv` (ใช้ id ใหม่) แล้วรัน ingest และ dbt

## ขั้น 2: Transform (`dbt/`)

```bash
docker compose exec airflow /opt/pipeline-venv/bin/dbt build \
  --project-dir /opt/project/dbt --profiles-dir /opt/project/dbt \
  --target-path /tmp/dbt-target --log-path /tmp/dbt-logs
```

(Windows PowerShell: พิมพ์รวมเป็นบรรทัดเดียวและตัด `\` ออก)

| ชั้น | หน้าที่ |
|---|---|
| `raw` | ข้อมูลตามที่ได้จาก API |
| `staging` | เปลี่ยนชื่อคอลัมน์ให้ชัด กรองค่าผิดปกติ |
| `marts` | join และสรุปผล พร้อมให้ BI และ ML ใช้ |

**แนวคิด**
- `source()` และ `ref()` ทำให้ dbt รู้ลำดับการสร้างตารางเอง
- data test คือ query ที่ต้องไม่คืนแถวใดเลย
- ฐานข้อมูลเก็บเวลาแบบ `timestamptz` แล้วแปลงเป็นเวลาไทยก่อนสรุปรายวัน

**แบบฝึกหัด:** สร้าง model `agg_air_quality_monthly.sql` จาก `agg_air_quality_daily` และเพิ่ม test

## ขั้น 3: Machine Learning (`pipeline/aq_pipeline/train.py`)

```bash
docker compose exec airflow bash -c "cd /opt/project/pipeline && /opt/pipeline-venv/bin/python -m aq_pipeline.train"
```

**โจทย์:** รู้ข้อมูลถึงเวลา t ทำนาย PM2.5 ที่เวลา t+24 ชั่วโมง

**แนวคิด**
- feature แบบ lag และ rolling มองย้อนหลังเท่านั้น
- ข้อมูลเวลาห้ามสุ่มแบ่ง train/test เพราะชั่วโมงติดกันคล้ายกันมาก คะแนนจะดีเกินจริง
- MAE คือคลาดเคลื่อนเฉลี่ยกี่ µg/m³ ต้องเทียบกับ baseline เสมอ
- วัดผลก่อน แล้วค่อยเทรนด้วยข้อมูลทั้งหมดเพื่อใช้งานจริง

**แบบฝึกหัด:** เพิ่ม lag 48 ชั่วโมงใน `build_features` และ `FEATURES` แล้วเทียบ MAE

## ขั้น 4: Orchestration (`dags/air_quality_pipeline.py`)

**แนวคิด**
- `ingest >> transform >> forecast` กำหนดลำดับ ถ้าขั้นก่อนล้มเหลว ขั้นถัดไปไม่รัน
- `retries` รับมือปัญหาชั่วคราว เช่น API ล่ม
- `catchup=False` ไม่สร้างรอบย้อนหลัง เพราะ ingest เติมช่องว่างเอง
- `schedule="15 */3 * * *"` คือนาทีที่ 15 ของทุก 3 ชั่วโมง

**แบบฝึกหัด:** เพิ่ม task ที่แจ้งเตือนใน log เมื่อพยากรณ์ PM2.5 เกิน 37.5

## ขั้น 5: Visualization
ดู [DASHBOARD.md](DASHBOARD.md)

## คำถามที่ควรตอบได้ (เตรียมสัมภาษณ์)
1. ทำไมต้องแยก raw, staging, marts
2. ถ้า DAG รันซ้ำ 2 รอบ ข้อมูลจะเป็นอย่างไร เพราะอะไร
3. data leakage คืออะไร โปรเจกต์นี้ป้องกันอย่างไร
4. ถ้าข้อมูลใหญ่ขึ้น 1,000 เท่า จะเปลี่ยนส่วนไหน (เช่น incremental model, partition, Databricks)
5. ถ้าโมเดลแพ้ baseline จะทำอะไรต่อ

## ต่อยอด
- เปลี่ยน mart รายชั่วโมงเป็น dbt incremental model
- ใช้พยากรณ์อากาศเป็น feature
- ลองโมเดล LSTM ด้วย PyTorch หรือ Keras แล้วเทียบกับโมเดลเดิม
- เพิ่มข้อมูลสถานีตรวจวัดจริงเพื่อเทียบกับค่าจากแบบจำลอง
- เพิ่ม GitHub Actions ให้รัน pytest อัตโนมัติ
