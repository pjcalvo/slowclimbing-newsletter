"""Orchestration that ties curation, rendering, persistence, and Buttondown together."""
from __future__ import annotations

from sqlalchemy.orm import Session

from .buttondown import ButtondownClient
from .config import settings
from .curate import build_sections, current_week_start
from .models import Issue
from .render import render_newsletter


def compile_issue(db: Session, push: bool = True) -> Issue:
    """Build this week's issue, persist it, and optionally push a Buttondown draft."""
    week_start = current_week_start()
    sections = build_sections(db)

    issue = Issue(
        week_start=week_start,
        subject="",
        body_markdown="",
        status="compiled",
    )
    db.add(issue)
    db.flush()

    subject = (
        f"{settings.newsletter_name} #{issue.id} — Week of "
        f"{week_start.strftime('%B %-d, %Y')}"
    )
    body = render_newsletter(
        sections,
        week_start,
        issue_number=issue.id,
        header_image_url=settings.newsletter_header_image_url,
    )
    issue.subject = subject
    issue.body_markdown = body
    db.commit()
    db.refresh(issue)

    if push:
        client = ButtondownClient()
        result = client.create_draft(subject, body)
        issue.buttondown_email_id = result.get("id")
        issue.status = "pushed"
        db.commit()
        db.refresh(issue)

    return issue


def send_issue(db: Session, issue: Issue) -> Issue:
    """Approve and send a previously compiled/pushed issue via Buttondown."""
    client = ButtondownClient()

    if not issue.buttondown_email_id:
        # Not pushed yet: create the draft first, then send.
        result = client.create_draft(issue.subject, issue.body_markdown)
        issue.buttondown_email_id = result.get("id")

    client.send_email(issue.buttondown_email_id)
    issue.status = "sent"
    db.commit()
    db.refresh(issue)
    return issue
