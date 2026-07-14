"""Tests for item selection and grouping."""
from __future__ import annotations

from datetime import datetime, timedelta

from app.curate import build_sections, current_week_start
from app.models import Item, Source


def _add_source(db, category: str, name: str) -> Source:
    source = Source(name=name, category=category, feed_url=f"http://x/{category}/{name}")
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def _add_item(db, source, suffix, days_ago, media_type):
    db.add(
        Item(
            source_id=source.id,
            guid=f"g-{suffix}",
            title=f"title-{suffix}",
            url=f"http://x/item/{suffix}",
            published_at=datetime.utcnow() - timedelta(days=days_ago),
            media_type=media_type,
        )
    )


def test_build_sections_windows_and_caps(db):
    video = _add_source(db, "video", "Vid")
    for i in range(7):
        _add_item(db, video, f"v{i}", days_ago=1, media_type="video")
    _add_item(db, video, "old", days_ago=30, media_type="video")  # outside window
    db.commit()

    sections = build_sections(db, lookback_days=7, per_section=5)

    assert len(sections) == 1
    assert sections[0]["category"] == "video"
    assert sections[0]["heading"] == "Videos"
    assert len(sections[0]["items"]) == 5  # capped; the 30-day-old item excluded


def test_build_sections_follows_section_order(db):
    news = _add_source(db, "news", "News")
    video = _add_source(db, "video", "Vid")
    _add_item(db, news, "n1", days_ago=0, media_type="article")
    _add_item(db, video, "v1", days_ago=0, media_type="video")
    db.commit()

    sections = build_sections(db, lookback_days=7, per_section=5)

    assert [s["category"] for s in sections] == ["video", "news"]


def test_current_week_start_is_monday():
    week_start = current_week_start(datetime(2026, 7, 9, 15, 30))
    assert week_start.weekday() == 0
    assert (week_start.hour, week_start.minute, week_start.second) == (0, 0, 0)
