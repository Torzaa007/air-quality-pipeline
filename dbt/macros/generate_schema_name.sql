{# ใช้ชื่อ schema ตามที่กำหนดตรงๆ (staging, marts) ไม่เติม prefix #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
