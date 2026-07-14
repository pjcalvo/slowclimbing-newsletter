"""Thin client for the Buttondown REST API.

Docs: https://docs.buttondown.com/api-emails-introduction
Flow: create an email with status="draft", review/edit in Buttondown, then send
by PATCHing status to "about_to_send".
"""
from __future__ import annotations

import httpx

from .config import settings

REQUEST_TIMEOUT = 30.0


class ButtondownError(RuntimeError):
    """Raised when the Buttondown API returns an error or is misconfigured."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        detail: object | None = None,
        metadata: dict | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.detail = detail
        self.metadata = metadata or {}


class ButtondownClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        self.api_key = api_key or settings.buttondown_api_key
        self.base_url = (base_url or settings.buttondown_api_base).rstrip("/")

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise ButtondownError(
                "BUTTONDOWN_API_KEY is not configured; set it in your environment/.env",
                code="missing_api_key",
            )
        return {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            response = httpx.request(
                method,
                url,
                headers=self._headers(),
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except httpx.HTTPError as exc:  # network-level failure
            raise ButtondownError(f"request to {url} failed: {exc}") from exc
        if response.status_code >= 300:
            try:
                error = response.json()
            except ValueError:
                error = {}
            code = error.get("code")
            detail = error.get("detail") or response.text
            raise ButtondownError(
                f"{method} {path} -> {response.status_code}: {detail}",
                status_code=response.status_code,
                code=code,
                detail=detail,
                metadata=error.get("metadata") or {},
            )
        return response.json() if response.content else {}

    def create_draft(self, subject: str, body: str) -> dict:
        """Create a draft email. Returns the created email object."""
        return self._request(
            "POST",
            "/emails",
            {"subject": subject, "body": body, "status": "draft"},
        )

    def send_email(self, email_id: str) -> dict:
        """Transition an existing email to sending."""
        return self._request(
            "PATCH",
            f"/emails/{email_id}",
            {"status": "about_to_send"},
        )

    def add_subscriber(self, email: str) -> dict:
        """Add a subscriber to the newsletter."""
        return self._request("POST", "/subscribers", {"email_address": email})
