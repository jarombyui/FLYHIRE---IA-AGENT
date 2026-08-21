"""LLM factory: OpenAI, DeepSeek (OpenAI-compatible), Anthropic, or deterministic fallback."""

from typing import Any

from loguru import logger

from app.utils.config import settings


def get_chat_model() -> Any | None:
    """Auto order without Anthropic: OpenAI → DeepSeek → Anthropic."""
    provider = (settings.LLM_PROVIDER or "auto").lower()

    if provider in {"auto", "openai"} and settings.has_openai:
        from langchain_openai import ChatOpenAI

        logger.info("Using OpenAI model {}", settings.OPENAI_MODEL)
        return ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            temperature=0.2,
        )

    if provider in {"auto", "deepseek"} and settings.has_deepseek:
        from langchain_openai import ChatOpenAI

        logger.info("Using DeepSeek model {} at {}", settings.DEEPSEEK_MODEL, settings.DEEPSEEK_BASE_URL)
        return ChatOpenAI(
            model=settings.DEEPSEEK_MODEL,
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            temperature=0.2,
        )

    if provider in {"auto", "anthropic"} and settings.has_anthropic:
        from langchain_anthropic import ChatAnthropic

        logger.info("Using Anthropic model {}", settings.ANTHROPIC_MODEL)
        return ChatAnthropic(
            model=settings.ANTHROPIC_MODEL,
            api_key=settings.ANTHROPIC_API_KEY,
            temperature=0.2,
        )

    logger.warning(
        "No LLM API key configured. Diagnostic and recommendation nodes will use "
        "the deterministic fallback so the prototype still runs."
    )
    return None
