# Thailand Air Quality Data Pipeline

Pipeline อัตโนมัติที่ดึงข้อมูลคุณภาพอากาศและสภาพอากาศของ 5 เมืองในไทย แปลงเป็นตารางพร้อมวิเคราะห์ พยากรณ์ PM2.5 ล่วงหน้า 24 ชั่วโมง และแสดงผลบน dashboard

```mermaid
flowchart LR
    A[Open-Meteo API] -->|Python| B[(PostgreSQL<br/>raw)]
    B -->|dbt| C[(staging)]
    C -->|dbt| D[(marts)]
    D -->|scikit-learn| E[(ml)]
    D --> F[Metabase]
    E --> F
    G[Apache Airflow] -. สั่งงานทุก 3 ชั่วโมง .-> A
```

| ส่วน | เครื่องมือ |
|---|---|
| Orchestration | Apache Airflow 3.4 |
| Ingestion | Python (requests, psycopg2) |
| Data warehouse | PostgreSQL 17 |
| Transformation / data tests | dbt Core 1.12 + SQL |
| Machine learning | scikit-learn (HistGradientBoostingRegressor) |
| Dashboard | Metabase |
| Environment | Docker Compose |

## เริ่มใช้งาน

ต้องมี Docker (เช่น Docker Desktop) แนะนำให้จัด RAM ให้ Docker อย่างน้อย 4 GB และต้องต่ออินเทอร์เน็ต

**1. ตั้งค่ารหัสผ่าน**

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

เปิด `.env` แล้วเปลี่ยนรหัสผ่านทุกตัว **ก่อน** รันครั้งแรก

**2. สร้างและเปิดระบบ** (ครั้งแรกใช้เวลาหลายนาที)

```bash
docker compose up -d --build
docker compose ps
```

**3. เข้า Airflow** ที่ http://localhost:8080 ด้วย user `admin` และรหัสจากคำสั่งนี้

```bash
docker compose exec airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated
```

เปิดสวิตช์ DAG `air_quality_pipeline` ระบบจะเริ่มรันเอง (หรือกด Trigger) รอจนทั้ง 3 task เป็นสีเขียว

**4. ตรวจข้อมูล**

```bash
docker compose exec postgres psql -U warehouse -d warehouse -c "select name_en, count(*), max(observed_at_local) from marts.fct_air_quality_hourly group by 1"
```

**5. สร้าง dashboard** ที่ http://localhost:3000 ตาม [docs/DASHBOARD.md](docs/DASHBOARD.md)

ปิดระบบ: `docker compose down` (ข้อมูลยังอยู่)

## โครงสร้างโปรเจกต์

```
dags/                  DAG ของ Airflow
pipeline/aq_pipeline/  ingest.py, train.py, db.py
dbt/                   seeds, models (staging, marts), tests
postgres/init.sh       สร้างฐานข้อมูลและ user อ่านอย่างเดียว
sql/dashboard/         query สำหรับ Metabase
tests/                 unit tests (pytest)
docs/                  คู่มือเรียนรู้และคู่มือ dashboard
```

## การออกแบบที่สำคัญ

- **รันซ้ำได้ (idempotent):** โหลดข้อมูลด้วย upsert ตาม `(location_id, observed_at)`
- **เติมช่องว่างเอง:** ถ้าปิดเครื่องไปหลายวัน รอบถัดไปดึงช่วงที่ขาดให้ (สูงสุด 92 วัน)
- **คุณภาพข้อมูล:** dbt test ตรวจค่าว่าง ข้อมูลซ้ำ และค่าที่ผิดช่วง ถ้าไม่ผ่านจะไม่เทรนโมเดล
- **ป้องกัน data leakage:** feature ใช้เฉพาะข้อมูลในอดีต แบ่ง train/test ตามเวลา และมี test ยืนยัน
- **วัดผลเทียบ baseline:** baseline คือ "อีก 24 ชั่วโมงค่าเท่ากับตอนนี้" โมเดลมีประโยชน์เมื่อ MAE ต่ำกว่านี้
- **สิทธิ์เท่าที่จำเป็น:** Metabase อ่านข้อมูลด้วย user `bi_reader` ที่แก้ข้อมูลไม่ได้

## ผลลัพธ์ (เติมจากการรันของคุณ)

| ตัวชี้วัด | ค่า |
|---|---|
| ช่วงข้อมูล | |
| MAE ของโมเดล (µg/m³) | |
| MAE ของ baseline (µg/m³) | |

```sql
select * from ml.model_metrics order by trained_at desc limit 5;
```

### Airflow DAG

![Airflow DAG overview](docs/images/airflow-dag.png)

### Metabase dashboard

![Metabase dashboard](docs/images/dashboard.png)

## ข้อจำกัด

- ข้อมูลเป็น **ค่าจากแบบจำลองบรรยากาศ** (CAMS ผ่าน Open-Meteo) ความละเอียดระดับหลายสิบกิโลเมตร **ไม่ใช่ค่าจากสถานีตรวจวัด** จึงไม่ควรใช้ตัดสินใจด้านสุขภาพ
- API ให้ข้อมูลย้อนหลังที่ pipeline ใช้ได้สูงสุด 92 วัน โมเดลจึงยังไม่เห็นครบทุกฤดู ยิ่งรันนานข้อมูลยิ่งสะสม
- โมเดลใช้สภาพอากาศ ณ เวลาที่พยากรณ์ ยังไม่ใช้พยากรณ์อากาศล่วงหน้า
- Airflow แบบ `standalone` เหมาะกับการเรียนรู้บนเครื่องตัวเอง ไม่ใช่ production

## ทดสอบ

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r airflow/requirements-pipeline.txt pytest
pytest
```

แนะนำ Python 3.12

## แก้ปัญหาที่พบบ่อย

| อาการ | วิธีแก้ |
|---|---|
| port 8080 / 3000 / 5433 ถูกใช้อยู่ | แก้เลขด้านซ้ายใน `ports` ของ `docker-compose.yml` |
| แก้รหัสใน `.env` แล้วต่อฐานข้อมูลไม่ได้ | `init.sh` รันครั้งแรกครั้งเดียว ถ้ายังไม่มีข้อมูลสำคัญให้ `docker compose down -v` (**ลบข้อมูลทั้งหมด**) แล้ว up ใหม่ |
| `init.sh` error เรื่อง `\r` | บันทึกไฟล์ด้วย line ending แบบ LF |
| task ingest ล้มเหลว | ดู log ใน Airflow และตรวจอินเทอร์เน็ต |
| ดู log ของ container | `docker compose logs airflow` |

## แหล่งข้อมูล

ข้อมูลจาก [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) และ Copernicus Atmosphere Monitoring Service (CAMS) ใช้ฟรีสำหรับงานที่ไม่ใช่เชิงพาณิชย์ โปรดตรวจเงื่อนไขล่าสุดก่อนนำไปใช้
