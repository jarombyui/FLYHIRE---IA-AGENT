"""Safe, user-facing copy. Never leak hosts, stacks, or secrets into the UI."""

from __future__ import annotations

import re

import requests

_HOST_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
_SECRET_RE = re.compile(r"(sk-|api[_-]?key|password|token)=?\S+", re.IGNORECASE)


def sanitize_user_error(exc: BaseException) -> str:
    """Map transport failures to operator language without internals."""
    if isinstance(exc, (requests.ConnectionError, requests.ConnectTimeout)):
        return "The operations API is offline. Start FastAPI, then retry."
    if isinstance(exc, requests.Timeout):
        return "The agent took too long to respond. Retry the same request."
    if isinstance(exc, requests.HTTPError):
        status = exc.response.status_code if exc.response is not None else None
        if status == 404:
            return "That decision session expired. Run the diagnosis again."
        if status == 400:
            return "The selected action is no longer valid. Choose another option."
        return "The API rejected the request. Check application logs."
    return "The request could not be completed. Check application logs."


def redact(text: str) -> str:
    cleaned = _HOST_RE.sub("[redacted]", text or "")
    return _SECRET_RE.sub("[redacted]", cleaned)


def risk_tone(risk: str | None) -> str:
    value = (risk or "medium").strip().lower()
    if value == "high":
        return "High risk · requires an operator"
    if value == "low":
        return "Low risk · still needs approval"
    return "Medium risk · operator decision"


def format_money(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"${float(value):,.0f}"


def format_pct(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"{float(value):.1f}%"
