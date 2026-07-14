"""Tests for public and API subscription handling."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.buttondown import ButtondownError
from app.main import app


class DuplicateSubscriberClient:
    def add_subscriber(self, email: str) -> dict:
        raise ButtondownError(
            "already subscribed",
            status_code=400,
            code="email_already_exists",
            detail="That email address is already subscribed.",
        )


class InvalidEmailClient:
    def add_subscriber(self, email: str) -> dict:
        raise ButtondownError(
            "invalid email",
            status_code=422,
            detail=[{"msg": "String should match email pattern"}],
        )


class MissingConfigClient:
    def add_subscriber(self, email: str) -> dict:
        raise ButtondownError("missing config", code="missing_api_key")

def test_subscribe_form_redirects_to_friendly_duplicate_message(monkeypatch):
    monkeypatch.setattr("app.main.ButtondownClient", lambda: DuplicateSubscriberClient())

    with TestClient(app) as client:
        response = client.post(
            "/subscribe",
            data={"email": "person@example.com"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"] == "/?already_subscribed=1"

        page = client.get(response.headers["location"])
        assert "You're already subscribed" in page.text


def test_subscribers_api_returns_friendly_duplicate_response(monkeypatch):
    monkeypatch.setattr("app.main.ButtondownClient", lambda: DuplicateSubscriberClient())

    with TestClient(app) as client:
        response = client.post("/subscribers", json={"email": "person@example.com"})

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "already_subscribed": True,
        "message": "That email address is already subscribed.",
    }


def test_subscribe_form_shows_invalid_email_message(monkeypatch):
    monkeypatch.setattr("app.main.ButtondownClient", lambda: InvalidEmailClient())

    with TestClient(app) as client:
        response = client.post(
            "/subscribe",
            data={"email": "not-an-email"},
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert "Please enter a valid email address." in response.text


def test_subscribe_form_shows_missing_config_message(monkeypatch):
    monkeypatch.setattr("app.main.ButtondownClient", lambda: MissingConfigClient())

    with TestClient(app) as client:
        response = client.post(
            "/subscribe",
            data={"email": "person@example.com"},
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert "Newsletter signup is not configured yet." in response.text
