"""
ChromaDB store: lưu trữ và tìm kiếm few-shot examples bằng semantic search.
"""

import logging
from typing import List, Dict

import chromadb
from chromadb.config import Settings as ChromaSettings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "few_shot_examples"


class ChromaStore:
    def __init__(self, persist_dir: str):
        self._client = chromadb.PersistentClient(
            path=persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("ChromaDB khởi tạo tại '%s', collection '%s'.", persist_dir, COLLECTION_NAME)

    # ─────────────────────────────────────────
    # Upsert / reload
    # ─────────────────────────────────────────
    def load_examples(self, examples: List[Dict]) -> int:
        """Xoá toàn bộ và nạp lại examples."""
        # Xoá collection cũ rồi tạo lại để đảm bảo sạch
        self._client.delete_collection(COLLECTION_NAME)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

        if not examples:
            return 0

        ids = [f"ex_{i}" for i in range(len(examples))]
        documents = [ex["question"] for ex in examples]
        metadatas = [
            {
                "sql": ex.get("sql", ""),
                "reasoning": ex.get("reasoning", ""),
                "viz_type": ex.get("viz_type", "Table"),
                "view_name": ex.get("view_name", ""),
            }
            for ex in examples
        ]

        self._collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        logger.info("Đã nạp %d examples vào ChromaDB.", len(examples))
        return len(examples)

    # ─────────────────────────────────────────
    # Semantic search
    # ─────────────────────────────────────────
    def search(self, query: str, top_k: int = 3) -> List[Dict]:
        """
        Tìm top_k examples gần nhất với query.
        Trả về list[dict] mỗi phần tử có: question, sql, reasoning, viz_type, view_name.
        """
        count = self._collection.count()
        if count == 0:
            logger.warning("ChromaDB rỗng, không có examples để tìm kiếm.")
            return []

        k = min(top_k, count)
        results = self._collection.query(query_texts=[query], n_results=k)

        examples = []
        for i, doc in enumerate(results["documents"][0]):
            meta = results["metadatas"][0][i]
            examples.append(
                {
                    "question": doc,
                    "sql": meta.get("sql", ""),
                    "reasoning": meta.get("reasoning", ""),
                    "viz_type": meta.get("viz_type", "Table"),
                    "view_name": meta.get("view_name", ""),
                }
            )
        return examples

    # ─────────────────────────────────────────
    # List all
    # ─────────────────────────────────────────
    def list_all(self) -> List[Dict]:
        """Trả về toàn bộ examples đang lưu."""
        count = self._collection.count()
        if count == 0:
            return []

        results = self._collection.get(include=["documents", "metadatas"])
        items = []
        for i, (doc_id, doc) in enumerate(zip(results["ids"], results["documents"])):
            meta = results["metadatas"][i]
            items.append(
                {
                    "id": doc_id,
                    "question": doc,
                    "sql": meta.get("sql", ""),
                    "reasoning": meta.get("reasoning", ""),
                    "viz_type": meta.get("viz_type", "Table"),
                    "view_name": meta.get("view_name", ""),
                }
            )
        return items

    def count(self) -> int:
        return self._collection.count()
