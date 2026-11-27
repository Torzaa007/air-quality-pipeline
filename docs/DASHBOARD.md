# สร้าง Dashboard ใน Metabase

ทำหลังจาก DAG รันสำเร็จอย่างน้อย 1 รอบ

## 1. ตั้งค่าครั้งแรก
1. เปิด http://localhost:3000 (ครั้งแรกอาจต้องรอ 1-2 นาที)
2. สร้างบัญชีผู้ดูแลของคุณ
3. เพิ่มฐานข้อมูล เลือก **PostgreSQL**

| ช่อง | ค่า |
|---|---|
| Display name | Air Quality |
| Host | `postgres` |
| Port | `5432` |
| Database name | `warehouse` |
| Username | `bi_reader` |
| Password | ค่า `BI_READER_PASSWORD` ใน `.env` |

> ใช้ `postgres:5432` เพราะ Metabase อยู่ใน network ของ Docker
> ส่วนโปรแกรมบนเครื่องคุณ (DBeaver, Power BI) ใช้ `localhost:5433`

ถ้าไม่เห็นตาราง: Admin settings > Databases > Air Quality > **Sync database schema**

## 2. สร้างกราฟ
เลือก New > SQL query วาง query จาก `sql/dashboard/` กดรัน เลือกรูปแบบกราฟ แล้ว Save

| ไฟล์ | กราฟ | แกน X | แกน Y / series |
|---|---|---|---|
| `01_latest_pm25.sql` | Bar | name_th | pm2_5 |
| `02_daily_trend.sql` | Line | local_date | avg_pm2_5 แยกตาม name_th |
| `03_exceed_days.sql` | Bar | name_th | days_over_standard |
| `04_next_24h_forecast.sql` | Line | forecast_time | predicted_pm2_5 แยกตาม name_th |
| `05_model_accuracy.sql` | Table | - | - |

กราฟแนวโน้มรายวัน: ใน Visualization settings เปิด **Goal line** ที่ `37.5` (ค่ามาตรฐาน PM2.5 เฉลี่ย 24 ชั่วโมงของไทย)

## 3. รวมเป็น Dashboard
New > Dashboard ตั้งชื่อ แล้วเพิ่มคำถามที่บันทึกไว้ ลำดับที่แนะนำ:

1. แถวบน: ค่าล่าสุด และจำนวนวันที่เกินมาตรฐาน
2. แถวกลาง: แนวโน้มรายวัน
3. แถวล่าง: พยากรณ์ 24 ชั่วโมง และความแม่นของโมเดล

ใส่ข้อความกำกับบน dashboard ว่าข้อมูลเป็นค่าจากแบบจำลอง ไม่ใช่สถานีตรวจวัด
