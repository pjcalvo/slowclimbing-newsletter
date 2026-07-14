"""Pydantic schemas for API responses."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ItemOut(BaseModel):
    id: int
    title: str
    url: str
    source_name: str
    category: str
    author: str | None = None
    summary: str | None = None
    published_at: datetime | None = None
    media_type: str


class IssueOut(BaseModel):
    id: int
    week_start: datetime
    status: str
    subject: str
    buttondown_email_id: str | None = None


class SubscriberIn(BaseModel):
    email: str
