"""HTTP client for the operations API. Timeouts and no secret logging."""

from __future__ import annotations

from typing import Any

import requests

DEFAULT_TIMEOUT = 20
CHAT_TIMEOUT = 120
APPROVE_TIMEOUT = 60


class AgentAPI:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def health(self) -> dict[str, Any]:
        response = requests.get(f"{self.base_url}/health", timeout=DEFAULT_TIMEOUT)
        response.raise_for_status()
        return response.json()

    def analysis(self, company_id: int) -> dict[str, Any]:
        response = requests.get(
            f"{self.base_url}/api/analysis/{int(company_id)}",
            timeout=DEFAULT_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    def chat(self, message: str, company_id: int, thread_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "message": message.strip(),
            "company_id": int(company_id),
        }
        if thread_id:
            payload["thread_id"] = thread_id
        response = requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=CHAT_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    def approve(
        self,
        thread_id: str,
        action_id: str,
        approved: bool,
        decided_by: str,
        confirmation: str = "",
        selected_action: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "thread_id": thread_id,
            "action_id": action_id,
            "approved": bool(approved),
            "decided_by": decided_by.strip() or "human_operator",
            "confirmation": confirmation,
        }
        if selected_action:
            payload["selected_action"] = selected_action
        response = requests.post(
            f"{self.base_url}/api/approve",
            json=payload,
            timeout=APPROVE_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()
