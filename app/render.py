"""Render newsletter sections into a Markdown issue body via Jinja2."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from .config import settings

TEMPLATES_DIR = Path(__file__).parent / "templates"

_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=False,  # Markdown output, not HTML
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)


def render_newsletter(
    sections: list[dict],
    week_start: datetime,
    newsletter_name: str | None = None,
    issue_number: int | None = None,
    header_image_url: str | None = None,
) -> str:
    template = _env.get_template("newsletter.md.j2")
    title = f"{newsletter_name or settings.newsletter_name}"
    if issue_number is not None:
        title = f"{title} #{issue_number}"
    title = f"{title} — Week of {week_start.strftime('%B %-d, %Y')}"
    return template.render(
        sections=sections,
        week_start=week_start,
        newsletter_name=newsletter_name or settings.newsletter_name,
        issue_number=issue_number,
        header_image_url=header_image_url,
        title=title,
    )
