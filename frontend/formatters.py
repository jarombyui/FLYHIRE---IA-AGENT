"""Safe, user-facing copy. Never leak hosts, stacks, or secrets into the UI."""

from __future__ import annotations

import re

import requests

_HOST_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
_SECRET_RE = re.compile(r"(sk-|api[_-]?key|password|token)=?\S+", re.IGNORECASE)
_OPERATOR_RE = re.compile(r"[^a-zA-Z0-9._\- ]+")


def _http_detail(exc: requests.HTTPError) -> str:
    response = getattr(exc, "response", None)
    if response is None:
        return ""
    try:
        payload = response.json()
    except ValueError:
        return ""
    if isinstance(payload, dict):
        detail = payload.get("detail")
        return detail if isinstance(detail, str) else ""
    return ""


def sanitize_user_error(exc: BaseException) -> str:
    """Map transport failures to operator language without internals."""
    if isinstance(exc, (requests.ConnectionError, requests.ConnectTimeout)):
        return "The operations API is offline. Start FastAPI, then retry."
    if isinstance(exc, requests.Timeout):
        return "The agent took too long to respond. Retry the same request."
    if isinstance(exc, requests.HTTPError):
        status = exc.response.status_code if exc.response is not None else None
        detail = _http_detail(exc).lower()
        if status == 404 or "thread" in detail or "unknown thread" in detail:
            return "That decision session expired. Run Step 2 again (do not reload the API mid-approval)."
        if "execute" in detail:
            return "Type EXECUTE on the confirm screen, then click Execute."
        if status == 400 or "action" in detail:
            return "That action is not in the current session. Run Step 2 again, then review it."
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


def sanitize_operator(name: str | None) -> str:
    """Keep audit actor names free of HTML, secrets, and control characters."""
    cleaned = _OPERATOR_RE.sub("", name or "")
    cleaned = " ".join(cleaned.split())
    return cleaned[:80]


def operator_is_valid(name: str | None) -> bool:
    return len(sanitize_operator(name)) >= 2
