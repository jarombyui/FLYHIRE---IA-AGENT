"""Knowledge retrieval. Uses cosine similarity over JSONB embeddings.

Local Windows PostgreSQL 18 does not include pgvector; storing vectors as JSONB
keeps DBeaver inspection simple and the rest of the CRM fully relational.
"""

from __future__ import annotations

import numpy as np
from loguru import logger

from app.db.models import KnowledgeDocument
from app.db.session import SessionLocal
from app.rag.embeddings import generate_embedding


def _cosine(left: list[float], right: list[float]) -> float:
    a = np.asarray(left, dtype=float)
    b = np.asarray(right, dtype=float)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def retrieve_context(query: str, limit: int = 5) -> list[dict]:
    query_vec = generate_embedding(query)
    try:
        with SessionLocal() as session:
            documents = session.query(KnowledgeDocument).all()
        ranked: list[dict] = []
        for doc in documents:
            if not doc.embedding:
                continue
            ranked.append(
                {
                    "id": doc.id,
                    "title": doc.title,
                    "content": doc.content,
                    "similarity": round(_cosine(query_vec, doc.embedding), 4),
                }
            )
        ranked.sort(key=lambda row: row["similarity"], reverse=True)
        results = ranked[:limit]
        logger.info("RAG retrieved {} documents for query", len(results))
        return results
    except Exception as exc:
        logger.exception("RAG retrieval failed: {}", exc)
        return []
