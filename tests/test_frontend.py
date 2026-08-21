"""Frontend helpers: no Streamlit, no network."""

from frontend.formatters import format_money, format_pct, redact, risk_tone, sanitize_user_error
import requests


class DummyHTTPError(requests.HTTPError):
    def __init__(self, status: int) -> None:
        super().__init__(f"{status} error")
        self.response = type("R", (), {"status_code": status})()


def test_sanitize_connection_error() -> None:
    message = sanitize_user_error(requests.ConnectionError("refused"))
    assert "offline" in message.lower()
    assert "localhost" not in message
    assert "8000" not in message


def test_sanitize_hides_urls_and_keys() -> None:
    text = redact("See http://localhost:8000 and sk-proj-SECRET and password=flyhire_pass")
    assert "localhost" not in text
    assert "sk-proj" not in text
    assert "flyhire_pass" not in text
    assert "[redacted]" in text


def test_http_404_maps_to_expired_session() -> None:
    assert "expired" in sanitize_user_error(DummyHTTPError(404)).lower()


def test_risk_and_money_copy() -> None:
    assert "High" in risk_tone("high")
    assert "approval" in risk_tone("low").lower()
    assert format_money(8000) == "$8,000"
    assert format_pct(12.29) == "12.3%"
