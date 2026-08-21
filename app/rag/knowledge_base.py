"""Load knowledge documents from JSON and persist embeddings in PostgreSQL."""

from __future__ import annotations

import json
from pathlib import Path

from loguru import logger
from sqlalchemy import delete

from app.db.models import KnowledgeDocument
from app.db.session import SessionLocal
from app.rag.embeddings import generate_embedding

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "knowledge_docs.json"


def load_documents() -> list[dict]:
    with DATA_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def ingest_documents(replace: bool = True) -> int:
    documents = load_documents()
    ingested = 0
    with SessionLocal() as session:
        if replace:
            session.execute(delete(KnowledgeDocument))
            session.flush()
        for doc in documents:
            title = doc["title"]
            content = doc["content"]
            combined = f"{title}\n\n{content}"
            embedding = generate_embedding(combined)
            session.add(
                KnowledgeDocument(
                    title=title,
                    content=content,
                    embedding=embedding,
                    extra_metadata=doc.get("metadata") or {},
                )
            )
            ingested += 1
        session.commit()
    logger.info("Ingested {} knowledge documents", ingested)
    return ingested


def main() -> None:
    ingest_documents()


if __name__ == "__main__":
    main()
