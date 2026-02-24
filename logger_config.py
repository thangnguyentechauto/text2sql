"""
Cấu hình logging tập trung: màu sắc trên console + file rotation.
"""

import logging
import logging.handlers
import os
import sys

# ─────────────────────────────────────────────────────────────────────────────
# ANSI color codes (hoạt động trên Windows 10+ / terminal hỗ trợ)
# ─────────────────────────────────────────────────────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"

BLACK   = "\033[30m"
RED     = "\033[31m"
GREEN   = "\033[32m"
YELLOW  = "\033[33m"
BLUE    = "\033[34m"
MAGENTA = "\033[35m"
CYAN    = "\033[36m"
WHITE   = "\033[37m"

BRIGHT_RED    = "\033[91m"
BRIGHT_GREEN  = "\033[92m"
BRIGHT_YELLOW = "\033[93m"
BRIGHT_BLUE   = "\033[94m"
BRIGHT_CYAN   = "\033[96m"
BRIGHT_WHITE  = "\033[97m"

LEVEL_COLORS = {
    "DEBUG":    CYAN,
    "INFO":     BRIGHT_GREEN,
    "WARNING":  BRIGHT_YELLOW,
    "ERROR":    BRIGHT_RED,
    "CRITICAL": f"{BOLD}{RED}",
}

# Màu theo module
MODULE_COLORS = {
    "main":                        BRIGHT_BLUE,
    "agent.sql_agent":             BRIGHT_CYAN,
    "agent.llm_client":            MAGENTA,
    "agent.prompt_builder":        DIM + WHITE,
    "vector_store.chroma_store":   YELLOW,
    "vector_store.example_loader": YELLOW,
    "uvicorn":                     DIM + WHITE,
    "uvicorn.error":               BRIGHT_RED,
    "uvicorn.access":              DIM + GREEN,
}


class ColorFormatter(logging.Formatter):
    """
    Formatter màu cho console.
    Format: TIME  LEVEL   MODULE            MESSAGE
    """

    FMT_TIME    = f"{DIM}%(asctime)s{RESET}"
    FMT_SEP     = f"{DIM} │ {RESET}"

    def format(self, record: logging.LogRecord) -> str:
        # Màu level
        level_color = LEVEL_COLORS.get(record.levelname, WHITE)
        level_str   = f"{level_color}{record.levelname:<8}{RESET}"

        # Màu module
        mod_color   = MODULE_COLORS.get(record.name, WHITE)
        mod_str     = f"{mod_color}{record.name:<32}{RESET}"

        # Message
        msg = super().format(record)
        # Chỉ lấy phần message (bỏ prefix mà super() đã thêm)
        msg_only = record.getMessage()
        if record.exc_info:
            msg_only += "\n" + self.formatException(record.exc_info)

        time_str = self.formatTime(record, self.datefmt)

        return (
            f"{DIM}{time_str}{RESET}"
            f"{self.FMT_SEP}"
            f"{level_str}"
            f"{self.FMT_SEP}"
            f"{mod_str}"
            f"{self.FMT_SEP}"
            f"{msg_only}"
        )


class PlainFormatter(logging.Formatter):
    """Formatter không màu cho file log."""
    pass


def setup_logging(log_dir: str = "./logs", log_level: str = "INFO") -> None:
    """
    Khởi tạo logging toàn app.
    - Console: màu, human-readable
    - File: plain text, rotate 5MB × 3 file
    """
    # Bật ANSI trên Windows
    if sys.platform == "win32":
        os.system("")  # kích hoạt VT100 mode

    os.makedirs(log_dir, exist_ok=True)
    level = getattr(logging, log_level.upper(), logging.INFO)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)  # bắt tất cả, filter ở handler

    # Xóa handler cũ (tránh duplicate khi uvicorn reload)
    root.handlers.clear()

    # ── Console handler ──────────────────────────────────────────────────────
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(
        ColorFormatter(datefmt="%H:%M:%S")
    )
    root.addHandler(console)

    # ── File handler (rotating) ───────────────────────────────────────────────
    file_handler = logging.handlers.RotatingFileHandler(
        filename=os.path.join(log_dir, "app.log"),
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)  # ghi tất cả vào file
    file_handler.setFormatter(
        PlainFormatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)-32s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(file_handler)

    # ── Thư viện bên thứ 3: chỉ giữ những gì hữu ích ────────────────────────
    # Uvicorn – bật hết để thấy access log + error trên terminal
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)

    # Suppress thư viện quá ồn, không cần thiết với người dùng
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("watchfiles").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)
    logging.getLogger("opentelemetry").setLevel(logging.ERROR)
    logging.getLogger("multipart").setLevel(logging.WARNING)
