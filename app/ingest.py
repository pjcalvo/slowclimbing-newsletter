"""Fetch and parse RSS/Atom feeds into normalized Item rows."""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone

import feedparser
import httpx
from sqlalchemy.orm import Session

from .models import Item, Source

# A browser-like User-Agent maximizes feed compatibility (e.g. Reddit rejects many
# bot UAs with 429/503). Feeds are public; we only read them.
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 30.0

_MEDIA_TYPE_BY_CATEGORY = {
    "video": "video",
    "podcast": "podcast",
    "community": "post",
    "news": "article",
}

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _media_type(category: str) -> str:
    return _MEDIA_TYPE_BY_CATEGORY.get(category, "article")


def _clean_summary(entry, max_len: int = 300) -> str | None:
    raw = entry.get("summary") or ""
    if not raw:
        return None
    text = _WS_RE.sub(" ", _TAG_RE.sub("", raw)).strip()
    if not text:
        return None
    return text[:max_len]


def _parse_published(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            # struct_time (UTC) -> naive UTC datetime
            return datetime.fromtimestamp(time.mktime(value), tz=timezone.utc).replace(
                tzinfo=None
            )
    return None


def _extract_thumbnail(entry) -> str | None:
    for key in ("media_thumbnail", "media_content"):
        media = entry.get(key)
        if isinstance(media, list) and media:
            url = media[0].get("url")
            if url:
                return url
    return None


def parse_entries(content: bytes | str, source: Source) -> list[dict]:
    """Parse raw feed content into a list of normalized item dicts (no DB access)."""
    parsed = feedparser.parse(content)
    items: list[dict] = []
    for entry in parsed.entries:
        url = entry.get("link")
        if not url:
            continue
        items.append(
            {
                "guid": entry.get("id") or url,
                "title": (entry.get("title") or "(untitled)").strip(),
                "url": url,
                "author": entry.get("author"),
                "summary": _clean_summary(entry),
                "published_at": _parse_published(entry),
                "media_type": _media_type(source.category),
                "thumbnail_url": _extract_thumbnail(entry),
            }
        )
    return items


def fetch_feed(url: str) -> bytes:
    """Fetch raw feed bytes with a descriptive User-Agent."""
    response = httpx.get(
        url,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return response.content


def ingest_source(db: Session, source: Source) -> int:
    """Fetch a single source and insert new items. Returns count of new items."""
    content = fetch_feed(source.feed_url)
    new_count = 0
    for data in parse_entries(content, source):
        exists = db.query(Item.id).filter(Item.url == data["url"]).first()
        if exists:
            continue
        db.add(Item(source_id=source.id, **data))
        new_count += 1
    db.commit()
    return new_count


def ingest_all(db: Session) -> dict[str, object]:
    """Ingest every enabled source, skipping (but reporting) failures."""
    results: dict[str, object] = {}
    total_new = 0
    sources = db.query(Source).filter(Source.enabled.is_(True)).all()
    for source in sources:
        try:
            count = ingest_source(db, source)
            results[source.name] = count
            total_new += count
        except Exception as exc:  # noqa: BLE001 - keep one bad feed from breaking the run
            db.rollback()
            results[source.name] = f"error: {exc}"
    results["_total_new"] = total_new
    return results
