"""
Ollama HTTP client – giao tiếp với local LLM qua OpenAI-compatible endpoint.
"""

import logging
from typing import List, Dict

import httpx

logger = logging.getLogger("agent.llm_client")


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.1,
        retries: int = 3,
    ) -> str:
        """
        Gọi Ollama /api/chat. Trả về nội dung text của assistant message.
        """
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": 1024,
            },
        }

        total_chars = sum(len(m.get("content", "")) for m in messages)
        logger.info(
            "  Gọi %s  model=%s  msgs=%d  prompt_chars=%d",
            url, self.model, len(messages), total_chars,
        )

        for attempt in range(1, retries + 1):
            try:
                if attempt > 1:
                    logger.warning("  Thử lại lần %d/%d...", attempt, retries)

                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(url, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    content = data["message"]["content"]

                    # Log usage nếu có
                    usage = data.get("prompt_eval_count"), data.get("eval_count")
                    if usage[0]:
                        logger.info(
                            "  Token  prompt=%s  completion=%s",
                            usage[0], usage[1],
                        )
                    return content

            except httpx.HTTPStatusError as exc:
                logger.error(
                    "  HTTP %d: %s",
                    exc.response.status_code,
                    exc.response.text[:200],
                )
                if attempt == retries:
                    raise

            except httpx.ConnectError:
                logger.error(
                    "  Không kết nối được Ollama tại %s  "
                    "(đảm bảo Ollama đang chạy: `ollama serve`)",
                    self.base_url,
                )
                if attempt == retries:
                    raise

            except httpx.TimeoutException:
                logger.error(
                    "  Timeout sau %ds  (model đang load hoặc quá chậm)",
                    self.timeout,
                )
                if attempt == retries:
                    raise

            except httpx.RequestError as exc:
                logger.error("  Request error: %s", exc)
                if attempt == retries:
                    raise

        raise RuntimeError("Ollama không phản hồi sau nhiều lần thử.")

    def is_available(self) -> bool:
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False
