"""Embedding generation with OpenAI, plus a deterministic local fallback."""

from __future__ import annotations

import hashlib

import numpy as np
from loguru import logger

from app.utils.config import settings

EMBEDDING_DIM = 1536


def _local_embedding(text: str) -> list[float]:
    """Stable 1536-d unit vector so pgvector still works without an API key."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    seed = int.from_bytes(digest[:8], "little")
    rng = np.random.default_rng(seed)
    vector = rng.standard_normal(EMBEDDING_DIM)
    norm = np.linalg.norm(vector)
    if norm == 0:
        return [0.0] * EMBEDDING_DIM
    return (vector / norm).tolist()


def generate_embedding(text: str) -> list[float]:
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("Cannot embed empty text")

    if settings.has_openai:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        response = client.embeddings.create(
            model=settings.EMBEDDING_MODEL,
            input=cleaned,
        )
        return list(response.data[0].embedding)

    logger.warning("OPENAI_API_KEY missing — using local hash embeddings")
    return _local_embedding(cleaned)
