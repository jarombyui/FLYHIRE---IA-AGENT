"""Structured logging with Loguru."""

import sys
from pathlib import Path

from loguru import logger

from app.utils.config import settings

LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def setup_logging() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.LOG_LEVEL,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
    )
    logger.add(
        LOG_DIR / "flyhire_{time:YYYY-MM-DD}.log",
        rotation="10 MB",
        retention="14 days",
        level=settings.LOG_LEVEL,
        encoding="utf-8",
        enqueue=True,
    )


setup_logging()
