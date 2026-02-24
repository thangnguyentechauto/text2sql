"""
Script tạo file Excel mẫu few_shot_examples.xlsx.
Chạy 1 lần: python create_excel.py
"""

import os
import pandas as pd

EXAMPLES = [
    {
        "question": "Tổng doanh thu tháng 1 năm 2024 là bao nhiêu?",
        "sql": "SELECT month_value, spm_percent, spmy_percent\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id = 20240131;",
        "reasoning": "Doanh thu tổng dùng CT_VDS_DT_TOTAL. Tháng 1/2024 → prd_id = 20240131 (ngày cuối tháng). Lấy MONTH_VALUE, SPM_PERCENT, SPMY_PERCENT.",
        "viz_type": "Card",
        "view_name": "tong_doanh_thu_thang",
    },
    {
        "question": "Ngày có doanh thu lớn nhất trong tháng 1/2024?",
        "sql": "SELECT prd_id, day_value\nFROM (\n    SELECT prd_id, day_value,\n           ROW_NUMBER() OVER (ORDER BY day_value DESC) AS rank\n    FROM service_fact\n    WHERE service_pk = 'CT_VDS_DT_TOTAL'\n      AND prd_id >= 20240101 AND prd_id < 20240201\n)\nWHERE rank = 1;",
        "reasoning": "ROW_NUMBER() OVER ORDER BY DAY_VALUE DESC để lấy ngày cao nhất trong khoảng tháng 1/2024.",
        "viz_type": "Card",
        "view_name": "ngay_doanh_thu_lon_nhat",
    },
    {
        "question": "Chênh lệch lũy kế doanh thu tháng 1/2024 và tháng 12/2023?",
        "sql": "SELECT (a.month_value - b.month_value) AS chenh_lech\nFROM\n    (SELECT month_value FROM service_fact\n     WHERE service_pk = 'CT_VDS_DT_TOTAL' AND prd_id = 20240131) a,\n    (SELECT month_value FROM service_fact\n     WHERE service_pk = 'CT_VDS_DT_TOTAL' AND prd_id = 20231231) b;",
        "reasoning": "Lấy MONTH_VALUE 2 mốc (20240131 và 20231231) rồi trừ nhau.",
        "viz_type": "Card",
        "view_name": "chenh_lech_luy_ke",
    },
    {
        "question": "Doanh thu theo từng ngày trong tháng 3/2024?",
        "sql": "SELECT prd_id, day_value\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id >= 20240301\n  AND prd_id < 20240401\nORDER BY prd_id;",
        "reasoning": "Lọc khoảng ngày tháng 3/2024, dùng DAY_VALUE, sắp xếp theo ngày.",
        "viz_type": "Line",
        "view_name": "doanh_thu_theo_ngay",
    },
    {
        "question": "Top 5 đơn vị có doanh thu cao nhất tháng 6/2024?",
        "sql": "SELECT org_code, org_name, month_value\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id = 20240630\nORDER BY month_value DESC\nFETCH FIRST 5 ROWS ONLY;",
        "reasoning": "Tháng 6/2024 → prd_id = 20240630. Sắp xếp MONTH_VALUE DESC, lấy 5 dòng đầu.",
        "viz_type": "Bar",
        "view_name": "top5_don_vi_doanh_thu",
    },
    {
        "question": "Doanh thu Quý 1/2024 so với kế hoạch?",
        "sql": "SELECT month_value, plan_value, spm_percent\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id = 20240331;",
        "reasoning": "Quý 1/2024 → ngày cuối quý prd_id = 20240331. SPM_PERCENT = % kế hoạch, PLAN_VALUE = kế hoạch.",
        "viz_type": "Card",
        "view_name": "doanh_thu_quy",
    },
    {
        "question": "So sánh doanh thu tháng 6/2024 và tháng 6/2023?",
        "sql": "SELECT\n    a.month_value AS dt_2024,\n    b.month_value AS dt_2023,\n    a.spmy_percent AS tang_truong_pct\nFROM\n    (SELECT month_value, spmy_percent FROM service_fact\n     WHERE service_pk = 'CT_VDS_DT_TOTAL' AND prd_id = 20240630) a,\n    (SELECT month_value FROM service_fact\n     WHERE service_pk = 'CT_VDS_DT_TOTAL' AND prd_id = 20230630) b;",
        "reasoning": "So sánh cùng kỳ: lấy 2 mốc 20240630 và 20230630, dùng SPMY_PERCENT từ bản ghi 2024.",
        "viz_type": "Bar",
        "view_name": "so_sanh_cung_ky",
    },
    {
        "question": "Tổng thuê bao tháng 4/2024?",
        "sql": "SELECT month_value, spm_percent\nFROM service_fact\nWHERE service_pk = 'CT_VDS_TB_TOTAL'\n  AND prd_id = 20240430;",
        "reasoning": "Thuê bao dùng SERVICE_PK = CT_VDS_TB_TOTAL. Tháng 4/2024 → prd_id = 20240430.",
        "viz_type": "Card",
        "view_name": "tong_thue_bao_thang",
    },
    {
        "question": "Doanh thu toàn năm 2023?",
        "sql": "SELECT month_value, spm_percent, spmy_percent\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id = 20231231;",
        "reasoning": "Năm 2023 → ngày cuối năm prd_id = 20231231. MONTH_VALUE là lũy kế cả năm.",
        "viz_type": "Card",
        "view_name": "doanh_thu_nam",
    },
    {
        "question": "Doanh thu từng tháng trong năm 2024?",
        "sql": "SELECT prd_id, month_value\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id IN (20240131,20240229,20240331,20240430,20240531,20240630,\n                 20240731,20240831,20240930,20241031,20241130,20241231)\nORDER BY prd_id;",
        "reasoning": "Lấy MONTH_VALUE tại ngày cuối mỗi tháng trong năm 2024 để vẽ xu hướng cả năm.",
        "viz_type": "Line",
        "view_name": "doanh_thu_tung_thang_nam",
    },
]

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "examples", "few_shot_examples.xlsx")

df = pd.DataFrame(EXAMPLES)
df.to_excel(OUTPUT_PATH, index=False)
print(f"✅ Đã tạo: {OUTPUT_PATH}  ({len(df)} examples)")
