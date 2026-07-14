"""Select and group recent items into newsletter sections."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .config import settings
from .models import Item, Source

# (category, heading) in the order sections should appear in the issue.
SECTION_ORDER: list[tuple[str, str]] = [
    ("video", "Videos"),
    ("news", "News & Articles"),
    ("community", "From the Community"),
    ("podcast", "Podcasts"),
]


def current_week_start(today: datetime | None = None) -> datetime:
    """Return midnight on the Monday of the current week (naive UTC)."""
    today = today or datetime.utcnow()
    monday = today.date() - timedelta(days=today.weekday())
    return datetime(monday.year, monday.month, monday.day)


def build_sections(
    db: Session,
    lookback_days: int | None = None,
    per_section: int | None = None,
) -> list[dict]:
    """Group recent items by category into ordered sections of plain dicts."""
    lookback_days = lookback_days if lookback_days is not None else settings.lookback_days
    per_section = per_section if per_section is not None else settings.items_per_section
    cutoff = datetime.utcnow() - timedelta(days=lookback_days)

    rows = (
        db.query(Item, Source)
        .join(Source, Item.source_id == Source.id)
        .filter(Item.published_at.isnot(None))
        .filter(Item.published_at >= cutoff)
        .order_by(Item.published_at.desc())
        .all()
    )

    grouped: dict[str, list[dict]] = defaultdict(list)
    for item, source in rows:
        grouped[source.category].append(
            {
                "id": item.id,
                "title": item.title,
                "url": item.url,
                "source_name": source.name,
                "summary": item.summary,
                "published_at": item.published_at,
                "media_type": item.media_type,
            }
        )

    sections: list[dict] = []
    for category, heading in SECTION_ORDER:
        entries = grouped.get(category, [])[:per_section]
        if entries:
            sections.append({"category": category, "heading": heading, "items": entries})
    return sections
