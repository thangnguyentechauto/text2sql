"""
Text2SQL Enterprise BI Agent – FastAPI Application
"""

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from logger_config import setup_logging
from config import settings
from models import (
    ExampleItem,
    HealthResponse,
    QueryRequest,
    ReloadResponse,
    SQLResponse,
)
from agent.sql_agent import SQLAgent

# ─────────────────────────────────────────────────────────────────────────────
# Logging – phải gọi trước khi import bất kỳ module nào khác dùng logger
# ─────────────────────────────────────────────────────────────────────────────
setup_logging(log_dir="./logs", log_level="INFO")
logger = logging.getLogger("main")

# Patch uvicorn loggers để dùng cùng handler với app
# (uvicorn mặc định đặt propagate=False nên log không lên root)
_console_handler = logging.root.handlers[0] if logging.root.handlers else None
for _uvicorn_logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
    _uv_logger = logging.getLogger(_uvicorn_logger_name)
    _uv_logger.handlers.clear()
    if _console_handler:
        _uv_logger.addHandler(_console_handler)
    _uv_logger.propagate = False

# ─────────────────────────────────────────────────────────────────────────────
# Global agent
# ─────────────────────────────────────────────────────────────────────────────
agent: Optional[SQLAgent] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent
    logger.info("=" * 60)
    logger.info("Khởi động Text2SQL Agent")
    logger.info("  Model  : %s", settings.ollama_model)
    logger.info("  Ollama : %s", settings.ollama_base_url)
    logger.info("  Excel  : %s", settings.excel_path)
    logger.info("=" * 60)

    agent = SQLAgent()

    logger.info("Agent sẵn sàng ✓")
    logger.info("  Examples : %d  (source: %s)", agent.examples_count, agent.last_source)
    logger.info("  Docs     : http://localhost:%d/docs", settings.app_port)
    logger.info("=" * 60)
    yield
    logger.info("Server đã tắt.")


# ─────────────────────────────────────────────────────────────────────────────
# FastAPI App
# ─────────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Text2SQL Enterprise BI Agent",
    description=(
        "Chuyển đổi câu hỏi tiếng Việt tự nhiên sang SQL cho hệ thống BI Viettel. "
        "Sử dụng Chain-of-Thought prompting + Few-shot RAG (ChromaDB) + Ollama LLM."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Middleware: log mọi request/response với timing
# ─────────────────────────────────────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    req_id = str(uuid.uuid4())[:8]
    t0 = time.perf_counter()

    logger.info("┌── [%s] %s %s", req_id, request.method, request.url.path)

    response = await call_next(request)

    elapsed = (time.perf_counter() - t0) * 1000
    status = response.status_code
    status_icon = "✓" if status < 400 else "✗"
    logger.info(
        "└── [%s] %s %d  %.0fms",
        req_id, status_icon, status, elapsed,
    )
    return response


# ─────────────────────────────────────────────────────────────────────────────
# Exception handlers
# ─────────────────────────────────────────────────────────────────────────────
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    body = await request.body()
    logger.error("422 Validation error")
    logger.error("  Body   : %s", body.decode("utf-8", errors="replace"))
    for err in exc.errors():
        logger.error("  Lỗi    : %s → %s", " > ".join(str(x) for x in err["loc"]), err["msg"])
    logger.error("  Hint   : POST /query với body JSON {\"user_query\": \"...\", \"top_k\": 3}")
    return JSONResponse(
        status_code=422,
        content={
            "detail": exc.errors(),
            "hint": 'Gửi JSON body: {"user_query": "câu hỏi", "top_k": 3}',
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/", response_model=HealthResponse, tags=["Health"])
def health_check():
    """Kiểm tra trạng thái service và Ollama."""
    ollama_ok = agent._llm.is_available() if agent else False
    status = "ok" if ollama_ok else "ollama_unavailable"
    if not ollama_ok:
        logger.warning("Ollama không phản hồi tại %s", settings.ollama_base_url)
    return HealthResponse(
        status=status,
        model=settings.ollama_model,
        examples_count=agent.examples_count if agent else 0,
    )


@app.post("/query", response_model=SQLResponse, tags=["Text2SQL"])
def query_sql(request: QueryRequest):
    """
    **Chuyển câu hỏi tiếng Việt sang SQL.**

    - Tìm kiếm few-shot examples tương tự trong ChromaDB
    - Inject vào System Prompt (Chain-of-Thought)
    - Gọi Ollama LLM để sinh SQL
    - Trả về JSON chuẩn gồm: sql, reasoning, viz_type, view_name
    """
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent chưa khởi tạo xong.")

    logger.info("Query nhận: \"%s\"  (top_k=%d)", request.user_query, request.top_k)

    try:
        result = agent.query(user_query=request.user_query, top_k=request.top_k)

        logger.info("Kết quả  : viz_type=%s  view=%s", result.viz_type, result.view_name)
        logger.info("SQL      :\n%s", result.sql)
        return result

    except Exception as exc:
        logger.exception("Lỗi xử lý query: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/examples/reload", response_model=ReloadResponse, tags=["Examples"])
def reload_examples():
    """
    **Reload lại few-shot examples** từ file Excel (hoặc fallback nếu không có Excel).
    """
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent chưa khởi tạo.")

    count, source = agent.reload()
    logger.info("Reload examples: %d items từ '%s'", count, source)
    return ReloadResponse(status="ok", loaded_count=count, source=source)


@app.get("/examples", response_model=List[ExampleItem], tags=["Examples"])
def list_examples():
    """**Liệt kê toàn bộ few-shot examples** đang lưu trong ChromaDB."""
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent chưa khởi tạo.")

    raw = agent.list_examples()
    logger.info("List examples: trả về %d items", len(raw))
    return [ExampleItem(**ex) for ex in raw]


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
    )
