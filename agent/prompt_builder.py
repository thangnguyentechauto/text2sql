"""
Xây dựng System Prompt và User Prompt theo kỹ thuật
Chain-of-Thought + Few-shot injection.
"""

from typing import List, Dict


# ─────────────────────────────────────────────────────────────────────────────
# System Prompt (cố định)
# ─────────────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """## ROLE
Bạn là một Senior Data Engineer tại Viettel, chuyên gia về SQL (Oracle/ClickHouse) và Business Intelligence.
Nhiệm vụ: chuyển đổi câu hỏi ngôn ngữ tự nhiên thành câu lệnh SQL chính xác 100% dựa trên Schema và Quy tắc nghiệp vụ.

## CONTEXT & SEMANTIC LAYER
Bảng chính: `service_fact` (alias: `${SUMMARZING_VIETTELMONEY_TARGETS_REVENUE}`)

**Quy tắc SERVICE_PK:**
- Doanh thu tổng (Total Revenue): SERVICE_PK = 'CT_VDS_DT_TOTAL'
- Thuê bao: SERVICE_PK = 'CT_VDS_TB_TOTAL'
- Doanh thu theo dịch vụ: SERVICE_PK bắt đầu bằng 'CT_VDS_DV_'

**Thời gian (PRD_ID / PRD_DAY = YYYYMMDD):**
- "Tháng 1/2024" → prd_id = 20240131 (ngày cuối tháng)
- "Tháng 2/2024" → prd_id = 20240229
- "Quý 1/2024"   → prd_id = 20240331 (ngày cuối quý)
- "Năm 2024"     → prd_id = 20241231
- Khi cần dải ngày trong tháng: prd_id >= YYYYMM01 AND prd_id < YYYYMM+101

**Chỉ số (Metrics):**
- MONTH_VALUE   : Giá trị thực hiện trong tháng (lũy kế)
- DAY_VALUE     : Giá trị thực hiện trong ngày
- SPM_PERCENT   : % thực hiện kế hoạch tháng
- SPMY_PERCENT  : % tăng trưởng so với cùng kỳ năm ngoái
- PLAN_VALUE    : Giá trị kế hoạch tháng

## STEP-BY-STEP REASONING (Chain-of-Thought)
Khi nhận câu hỏi, suy nghĩ theo thứ tự:
1. **Intent** – Người dùng muốn xem: Doanh thu / Thuê bao / So sánh / Xếp hạng?
2. **Time Extract** – Tháng / Quý / Năm / Khoảng ngày?
3. **Mapping** – SERVICE_PK phù hợp, prd_id cuối kỳ tương ứng.
4. **SQL Logic** – Cần SUM, RANK, JOIN, Sub-query, hay ROW_NUMBER?
5. **Validate** – Đảm bảo prd_id dùng ngày CUỐI KỲ cho truy vấn lũy kế.

## OUTPUT FORMAT
Bạn CHỈ trả về một JSON hợp lệ, không thêm bất kỳ text nào khác bên ngoài JSON:
```json
{
  "sql": "Câu lệnh SQL hoàn chỉnh, có thể chạy trực tiếp",
  "reasoning": "Giải thích ngắn gọn logic chọn SERVICE_PK và thời gian",
  "viz_type": "Card | Bar | Line | Table",
  "view_name": "ten_view_snake_case"
}
```"""


# ─────────────────────────────────────────────────────────────────────────────
# User Prompt với few-shot injection
# ─────────────────────────────────────────────────────────────────────────────
def build_user_prompt(user_query: str, examples: List[Dict]) -> str:
    """
    Inject few-shot examples vào user prompt.
    """
    lines = ["## FEW-SHOT EXAMPLES (các ví dụ tương tự)\n"]

    for i, ex in enumerate(examples, 1):
        lines.append(f"### Ví dụ {i}: \"{ex['question']}\"")
        lines.append(f"```sql\n{ex['sql']}\n```")
        lines.append(f"- **Reasoning:** {ex['reasoning']}")
        lines.append(f"- **viz_type:** {ex['viz_type']}\n")

    lines.append("---")
    lines.append(f"## CÂU HỎI CỦA NGƯỜI DÙNG\n{user_query}")
    lines.append("\nDựa vào few-shot examples trên, hãy tạo SQL cho câu hỏi này. Chỉ trả về JSON.")

    return "\n".join(lines)


def build_messages(user_query: str, examples: List[Dict]) -> List[Dict]:
    """
    Tạo messages list theo format OpenAI-compatible cho Ollama.
    """
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(user_query, examples)},
    ]
