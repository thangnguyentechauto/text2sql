"""
SQL Agent – điều phối toàn bộ luồng: query → few-shot retrieval → LLM → SQL JSON.
"""

import json
import logging
import re
import time
from typing import List, Optional, Tuple

from config import settings
from models import SQLResponse
from vector_store.chroma_store import ChromaStore
from vector_store.example_loader import load_examples
from agent.llm_client import OllamaClient
from agent.prompt_builder import build_messages

logger = logging.getLogger("agent.sql_agent")


class SQLAgent:
    def __init__(self):
        self._store = ChromaStore(persist_dir=settings.chroma_persist_dir)
        self._llm = OllamaClient(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout=settings.ollama_timeout,
        )
        self._last_source = "unknown"
        self._init_store()

    # ─────────────────────────────────────────
    # Init
    # ─────────────────────────────────────────
    def _init_store(self):
        examples, source = load_examples(settings.excel_path)
        self._store.load_examples(examples)
        self._last_source = source

    def reload(self) -> Tuple[int, str]:
        """Reload examples từ Excel (hoặc fallback). Trả về (count, source)."""
        examples, source = load_examples(settings.excel_path)
        count = self._store.load_examples(examples)
        self._last_source = source
        return count, source

    # ─────────────────────────────────────────
    # Core query
    # ─────────────────────────────────────────
    def query(self, user_query: str, top_k: Optional[int] = None) -> SQLResponse:
        k = top_k or settings.top_k_examples
        logger.info("─" * 55)
        logger.info("STEP 1/3  ChromaDB search  (top_k=%d)", k)

        # 1. Tìm few-shot examples
        t0 = time.perf_counter()
        examples = self._store.search(user_query, top_k=k)
        t_search = (time.perf_counter() - t0) * 1000

        logger.info("  → Tìm được %d examples  [%.0fms]", len(examples), t_search)
        for i, ex in enumerate(examples, 1):
            logger.info("  %d. \"%s\"", i, ex["question"])

        # 2. Gọi LLM
        logger.info("STEP 2/3  Ollama LLM inference  (model=%s)", settings.ollama_model)
        messages = build_messages(user_query, examples)
        t0 = time.perf_counter()
        raw_response = self._llm.chat(messages, temperature=0.05)
        t_llm = (time.perf_counter() - t0) * 1000
        logger.info("  → LLM phản hồi  [%.0fms]  (%d chars)", t_llm, len(raw_response))

        # 3. Parse JSON
        logger.info("STEP 3/3  Parse JSON response")
        t0 = time.perf_counter()
        parsed = self._parse_response(raw_response)
        t_parse = (time.perf_counter() - t0) * 1000
        logger.info("  → Parse xong  [%.0fms]", t_parse)

        total_ms = t_search + t_llm + t_parse
        logger.info(
            "TỔNG  search=%.0fms  llm=%.0fms  parse=%.0fms  →  %.0fms",
            t_search, t_llm, t_parse, total_ms,
        )
        logger.info("─" * 55)

        return SQLResponse(
            sql=parsed.get("sql", ""),
            reasoning=parsed.get("reasoning", ""),
            viz_type=parsed.get("viz_type", "Table"),
            view_name=parsed.get("view_name", ""),
            examples_used=[ex["question"] for ex in examples],
        )

    # ─────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────
    @staticmethod
    def _parse_response(raw: str) -> dict:
        """Trích xuất JSON từ response LLM (có thể bọc trong markdown code block)."""
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            json_str = match.group(0) if match else raw

        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            logger.error("Không parse được JSON từ LLM. Raw response:\n%s", raw)
            return {
                "sql": raw,
                "reasoning": "LLM trả về nội dung không phải JSON hợp lệ.",
                "viz_type": "Table",
                "view_name": "unknown",
            }

    @property
    def examples_count(self) -> int:
        return self._store.count()

    @property
    def last_source(self) -> str:
        return self._last_source

    def list_examples(self) -> List[dict]:
        return self._store.list_all()
