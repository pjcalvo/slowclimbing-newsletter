"""Tests for feed parsing and normalization (no network)."""
from __future__ import annotations

from pathlib import Path

from app.ingest import parse_entries
from app.models import Source

FIXTURES = Path(__file__).parent / "fixtures"


def _source(category: str) -> Source:
    return Source(id=1, name="Test", category=category, feed_url="http://x/feed")


def test_parse_youtube_atom():
    content = (FIXTURES / "youtube_atom.xml").read_bytes()
    items = parse_entries(content, _source("video"))

    assert len(items) == 2
    first = items[0]
    assert first["title"] == "Big Send at the Crag"
    assert first["url"] == "https://www.youtube.com/watch?v=VID1"
    assert first["media_type"] == "video"
    assert first["author"] == "Test Climber"
    assert first["published_at"] is not None
    assert first["thumbnail_url"] == "https://i.ytimg.com/vi/VID1/hqdefault.jpg"


def test_parse_news_rss_strips_html():
    content = (FIXTURES / "news_rss.xml").read_bytes()
    items = parse_entries(content, _source("news"))

    assert len(items) == 1
    item = items[0]
    assert item["media_type"] == "article"
    assert item["url"] == "https://example.com/news/9c"
    assert item["summary"] == "Big news today."
    assert "<" not in (item["summary"] or "")
    assert item["published_at"] is not None
