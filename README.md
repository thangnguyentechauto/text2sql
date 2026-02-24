# Text2SQL Enterprise BI Agent

Hệ thống chuyển đổi câu hỏi tiếng Việt → SQL cho BI Viettel/EVN.

**Stack:** FastAPI · ChromaDB · Ollama (DeepSeek/Qwen2.5) · Chain-of-Thought · Few-shot RAG

---

## Cấu trúc dự án

```
text2sql_agent/
├── main.py                        # FastAPI app
├── config.py                      # Cấu hình (đọc từ .env)
├── models.py                      # Pydantic models
├── create_excel.py                # Script tạo file Excel mẫu
├── agent/
│   ├── llm_client.py              # Ollama HTTP client
│   ├── prompt_builder.py          # Chain-of-Thought prompt
│   └── sql_agent.py               # Orchestration chính
├── vector_store/
│   ├── chroma_store.py            # ChromaDB wrapper
│   └── example_loader.py          # Đọc Excel + fallback hard-code
├── examples/
│   └── few_shot_examples.xlsx     # Few-shot examples (tạo bằng create_excel.py)
├── requirements.txt
└── .env.example
```

---

## Cài đặt & Khởi chạy

### 1. Cài đặt Python dependencies

```bash
cd text2sql_agent
pip install -r requirements.txt
```

### 2. Cài và chạy Ollama

```bash
# Cài Ollama: https://ollama.com
ollama pull deepseek-r1:7b
ollama serve          # hoặc Ollama tự chạy nền trên Windows
```

### 3. Cấu hình môi trường

```bash
cp .env.example .env
# Chỉnh OLLAMA_MODEL nếu dùng model khác (qwen2.5:7b, llama3.1:8b...)
```

### 4. Tạo file Excel few-shot (lần đầu)

```bash
python create_excel.py
# → tạo examples/few_shot_examples.xlsx với 10 ví dụ mẫu
```

### 5. Chạy server

```bash
python main.py
# hoặc
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 6. Mở Swagger UI

```
http://localhost:8000/docs
```

---

## API Endpoints

| Method | Path | Mô tả |
|--------|------|--------|
| GET | `/` | Health check + trạng thái Ollama |
| POST | `/query` | **Chính** – chuyển câu hỏi → SQL JSON |
| GET | `/examples` | Liệt kê toàn bộ few-shot examples |
| POST | `/examples/reload` | Reload lại examples từ Excel |

---

## Ví dụ sử dụng

### POST /query

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"user_query": "Tổng doanh thu tháng 1 năm 2024 là bao nhiêu?", "top_k": 3}'
```

**Response:**

```json
{
  "sql": "SELECT month_value, spm_percent, spmy_percent\nFROM service_fact\nWHERE service_pk = 'CT_VDS_DT_TOTAL'\n  AND prd_id = 20240131;",
  "reasoning": "Doanh thu tổng dùng CT_VDS_DT_TOTAL. Tháng 1/2024 → prd_id = 20240131.",
  "viz_type": "Card",
  "view_name": "tong_doanh_thu_thang",
  "examples_used": [
    "Tổng doanh thu tháng 1 năm 2024 là bao nhiêu?",
    "Doanh thu Quý 1/2024 so với kế hoạch?",
    "Doanh thu toàn năm 2023?"
  ]
}
```

---

## Thêm few-shot examples

Mở `examples/few_shot_examples.xlsx`, thêm dòng mới với 5 cột:

| question | sql | reasoning | viz_type | view_name |
|---|---|---|---|---|
| Câu hỏi tiếng Việt | SELECT ... | Giải thích logic | Card/Bar/Line/Table | ten_view |

Sau đó gọi `POST /examples/reload` để ChromaDB cập nhật.

---

## Thay đổi model Ollama

Sửa file `.env`:

```
OLLAMA_MODEL=qwen2.5:7b
```

Hoặc thay đổi trong `config.py`. Model hỗ trợ tốt: `deepseek-r1:7b`, `qwen2.5:7b`, `llama3.1:8b`.
