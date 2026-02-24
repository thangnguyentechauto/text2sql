from pydantic import BaseModel, Field
from typing import List, Optional


class QueryRequest(BaseModel):
    user_query: str = Field(..., description="Câu hỏi bằng tiếng Việt tự nhiên")
    top_k: int = Field(default=3, ge=1, le=10, description="Số lượng few-shot examples cần lấy")

    model_config = {
        "json_schema_extra": {
            "example": {
                "user_query": "Tổng doanh thu tháng 1 năm 2024 là bao nhiêu?",
                "top_k": 3,
            }
        }
    }


class SQLResponse(BaseModel):
    sql: str = Field(..., description="Câu lệnh SQL hoàn chỉnh")
    reasoning: str = Field(..., description="Giải thích logic lựa chọn")
    viz_type: str = Field(..., description="Loại biểu đồ gợi ý: Card/Bar/Line/Table")
    view_name: str = Field(..., description="Tên view/báo cáo tương ứng")
    examples_used: List[str] = Field(default_factory=list, description="Danh sách câu hỏi few-shot đã dùng")


class ExampleItem(BaseModel):
    id: str
    question: str
    sql: str
    reasoning: str
    viz_type: str
    view_name: Optional[str] = ""


class ReloadResponse(BaseModel):
    status: str
    loaded_count: int
    source: str


class HealthResponse(BaseModel):
    status: str
    model: str
    examples_count: int
