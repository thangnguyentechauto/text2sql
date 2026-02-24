"""
Load few-shot examples từ file Excel.
Nếu Excel không tồn tại hoặc lỗi → dùng FALLBACK_EXAMPLES hard-code.
"""

import os
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Hard-coded fallback examples (từ prompt gốc)
# ─────────────────────────────────────────────
FALLBACK_EXAMPLES: List[Dict] = [
    {
        "question": "Tổng doanh thu tháng 1 năm 2024 là bao nhiêu?",
        "sql": (
            "SELECT month_value, spm_percent, spmy_percent\n"
            "FROM service_fact\n"
            "WHERE service_pk = 'CT_VDS_DT_TOTAL'\n"
            "  AND prd_id = 20240131;"
        ),
        "reasoning": (
            "Doanh thu tổng luôn dùng SERVICE_PK = 'CT_VDS_DT_TOTAL'. "
            "'Tháng 1/2024' tương ứng ngày cuối tháng prd_id = 20240131. "
            "Lấy MONTH_VALUE (thực hiện tháng), SPM_PERCENT (% kế hoạch), SPMY_PERCENT (% so cùng kỳ)."
        ),
        "viz_type": "Card",
        "view_name": "tong_doanh_thu_thang",
    },
    {
        "question": "Ngày có doanh thu lớn nhất trong tháng 1/2024?",
        "sql": (
            "SELECT prd_id, day_value\n"
            "FROM (\n"
            "    SELECT prd_id, day_value,\n"
            "           ROW_NUMBER() OVER (ORDER BY day_value DESC) AS rank\n"
            "    FROM service_fact\n"
            "    WHERE service_pk = 'CT_VDS_DT_TOTAL'\n"
            "      AND prd_id >= 20240101\n"
            "      AND prd_id < 20240201\n"
            ")\n"
            "WHERE rank = 1;"
        ),
        "reasoning": (
            "Tìm max theo DAY_VALUE trong khoảng ngày của tháng 1/2024 "
            "(20240101 ≤ prd_id < 20240201) bằng ROW_NUMBER() OVER ORDER BY DESC."
        ),
        "viz_type": "Card",
        "view_name": "ngay_doanh_thu_lon_nhat",
    },
    {
        "question": "Chênh lệch lũy kế doanh thu tháng 1/2024 và tháng 12/2023?",
        "sql": (
            "SELECT (a.month_value - b.month_value) AS chenh_lech\n"
            "FROM\n"
            "    (SELECT month_value FROM service_fact\n"
            "     WHERE service_pk = 'CT_VDS_DT_TOTAL' AND prd_id = 20240131) a,\n"
            "    (SELECT month_value FROM service_fact\n"
            "     WHERE service_pk = 'CT_VDS_DT_TOTAL' AND prd_id = 20231231) b;"
        ),
        "reasoning": (
            "Lấy MONTH_VALUE của 2 mốc thời gian (cuối tháng 1/2024 và cuối tháng 12/2023) "
            "rồi tính hiệu. Mỗi subquery lọc đúng prd_id theo ngày cuối tháng."
        ),
        "viz_type": "Card",
        "view_name": "chenh_lech_luy_ke",
    },
    {
        "question": "Doanh thu theo từng ngày trong tháng 3/2024?",
        "sql": (
            "SELECT prd_id, day_value\n"
            "FROM service_fact\n"
            "WHERE service_pk = 'CT_VDS_DT_TOTAL'\n"
            "  AND prd_id >= 20240301\n"
            "  AND prd_id < 20240401\n"
            "ORDER BY prd_id;"
        ),
        "reasoning": (
            "Lọc theo khoảng ngày của tháng 3/2024, sắp xếp theo ngày tăng dần, "
            "dùng DAY_VALUE để xem doanh thu từng ngày."
        ),
        "viz_type": "Line",
        "view_name": "doanh_thu_theo_ngay",
    },
    {
        "question": "Top 5 đơn vị có doanh thu cao nhất tháng 6/2024?",
        "sql": (
            "SELECT org_code, org_name, month_value\n"
            "FROM service_fact\n"
            "WHERE service_pk = 'CT_VDS_DT_TOTAL'\n"
            "  AND prd_id = 20240630\n"
            "ORDER BY month_value DESC\n"
            "FETCH FIRST 5 ROWS ONLY;"
        ),
        "reasoning": (
            "Lọc tháng 6/2024 (prd_id = 20240630), sắp xếp MONTH_VALUE giảm dần, "
            "lấy 5 dòng đầu tiên."
        ),
        "viz_type": "Bar",
        "view_name": "top5_don_vi_doanh_thu",
    },
    {
        "question": "Doanh thu Quý 1/2024 so với kế hoạch?",
        "sql": (
            "SELECT month_value, spm_percent, spmy_percent\n"
            "FROM service_fact\n"
            "WHERE service_pk = 'CT_VDS_DT_TOTAL'\n"
            "  AND prd_id = 20240331;"
        ),
        "reasoning": (
            "Quý 1/2024 tương ứng ngày cuối quý prd_id = 20240331. "
            "SPM_PERCENT cho biết % thực hiện kế hoạch quý."
        ),
        "viz_type": "Card",
        "view_name": "doanh_thu_quy",
    },
]


def load_examples(excel_path: str) -> tuple[List[Dict], str]:
    """
    Trả về (examples, source) trong đó source là 'excel' hoặc 'fallback'.
    """
    if not os.path.exists(excel_path):
        logger.warning("Excel '%s' không tìm thấy → dùng fallback hard-code.", excel_path)
        return FALLBACK_EXAMPLES, "fallback"

    try:
        import pandas as pd

        df = pd.read_excel(excel_path, dtype=str).fillna("")
        required_cols = {"question", "sql", "reasoning", "viz_type"}
        if not required_cols.issubset(set(df.columns)):
            missing = required_cols - set(df.columns)
            logger.error("Excel thiếu cột %s → dùng fallback.", missing)
            return FALLBACK_EXAMPLES, "fallback"

        examples = df.to_dict(orient="records")
        # Chuẩn hoá key
        for ex in examples:
            ex.setdefault("view_name", "")

        logger.info("Đã load %d examples từ Excel '%s'.", len(examples), excel_path)
        return examples, "excel"

    except Exception as exc:
        logger.error("Lỗi đọc Excel: %s → dùng fallback.", exc)
        return FALLBACK_EXAMPLES, "fallback"
