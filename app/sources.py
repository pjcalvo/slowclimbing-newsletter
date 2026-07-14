"""Load the curated feed list from YAML and sync it into the database."""
from __future__ import annotations

from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from .config import settings
from .models import Source

VALID_CATEGORIES = {"video", "news", "community", "podcast"}


def load_sources_config(path: str | None = None) -> list[dict]:
    """Read sources.yaml into a flat list of source dicts.

    Expected YAML shape::

        sources:
          video:
            - name: "Channel"
              feed_url: "https://..."
          news:
            - name: "Site"
              feed_url: "https://..."
    """
    path = path or settings.sources_file
    file = Path(path)
    if not file.exists():
        return []

    data = yaml.safe_load(file.read_text()) or {}
    result: list[dict] = []
    for category, entries in (data.get("sources") or {}).items():
        if category not in VALID_CATEGORIES:
            continue
        for entry in entries or []:
            if not entry.get("feed_url") or not entry.get("name"):
                continue
            result.append(
                {
                    "name": entry["name"],
                    "category": category,
                    "feed_url": entry["feed_url"],
                    "enabled": entry.get("enabled", True),
                }
            )
    return result


def sync_sources(db: Session, path: str | None = None) -> dict[str, int]:
    """Upsert sources from YAML into the database. Returns counts."""
    config = load_sources_config(path)
    existing = {s.feed_url: s for s in db.query(Source).all()}
    added = 0
    updated = 0
    for entry in config:
        source = existing.get(entry["feed_url"])
        if source is None:
            db.add(Source(**entry))
            added += 1
        else:
            source.name = entry["name"]
            source.category = entry["category"]
            source.enabled = entry["enabled"]
            updated += 1
    db.commit()
    return {"added": added, "updated": updated, "total": len(config)}
