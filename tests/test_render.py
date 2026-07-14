"""Tests for Markdown rendering."""
from __future__ import annotations

from datetime import datetime

from app.render import render_newsletter


def test_render_contains_headings_and_links():
    sections = [
        {
            "category": "video",
            "heading": "Videos",
            "items": [
                {
                    "id": 1,
                    "title": "Big Send",
                    "url": "https://youtube.com/watch?v=1",
                    "source_name": "Test Channel",
                    "summary": "A summary.",
                    "published_at": datetime(2026, 7, 1),
                    "media_type": "video",
                }
            ],
        }
    ]

    md = render_newsletter(sections, datetime(2026, 7, 6), "Slow Climbing")

    assert md.startswith("# Slow Climbing")
    assert "## Videos" in md
    assert "[Big Send](https://youtube.com/watch?v=1)" in md
    assert "Test Channel" in md
    assert "A summary." in md


def test_render_handles_empty_sections():
    md = render_newsletter([], datetime(2026, 7, 6), "Slow Climbing")
    assert "# Slow Climbing" in md
    assert "subscribed to Slow Climbing" in md


def test_render_includes_issue_number_and_header_image():
    md = render_newsletter(
        [],
        datetime(2026, 7, 6),
        "Slow Climbing",
        issue_number=12,
        header_image_url="https://example.com/header.jpg",
    )

    assert md.startswith("![Slow Climbing](https://example.com/header.jpg)")
    assert "# Slow Climbing #12 — Week of July 6, 2026" in md
