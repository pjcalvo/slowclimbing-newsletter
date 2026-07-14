"""FastAPI application: lifespan setup, scheduler, and MVP endpoints."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from .buttondown import ButtondownClient, ButtondownError
from .config import settings
from .database import SessionLocal, get_db, init_db
from .ingest import ingest_all
from .models import Issue, Item, Source
from .scheduler import scheduler, start_scheduler
from .schemas import IssueOut, ItemOut, SubscriberIn
from .service import compile_issue, send_issue
from .sources import sync_sources

APP_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        sync_sources(db)
    finally:
        db.close()
    if settings.enable_scheduler:
        start_scheduler()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(title="Slow Climbing", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    subscribed: bool = Query(default=False),
    already_subscribed: bool = Query(default=False),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Public landing page with signup CTA and latest collected links."""
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "latest_items": _latest_site_items(db),
            "merch_image_exists": (APP_DIR / "static" / "merch-coming-soon.jpg").exists(),
            "subscribed": subscribed,
            "already_subscribed": already_subscribed,
            "error": error,
        },
    )


@app.post("/subscribe")
def subscribe(email: str = Form(...)) -> RedirectResponse:
    """Public signup form. Buttondown handles the actual subscriber record."""
    try:
        ButtondownClient().add_subscriber(email)
    except ButtondownError as exc:
        if exc.code == "email_already_exists":
            return RedirectResponse("/?already_subscribed=1", status_code=303)
        return RedirectResponse(
            f"/?{urlencode({'error': _public_buttondown_error(exc)})}",
            status_code=303,
        )
    return RedirectResponse("/?subscribed=1", status_code=303)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/ingest")
def run_ingest(db: Session = Depends(get_db)) -> dict:
    """Sync sources from sources.yaml, then fetch all enabled feeds."""
    sources = sync_sources(db)
    results = ingest_all(db)
    return {"sources": sources, "results": results}


@app.get("/items", response_model=list[ItemOut])
def list_items(
    days: int = Query(default=7, ge=1, le=90),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[ItemOut]:
    """List recently published candidate items."""
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(Item, Source)
        .join(Source, Item.source_id == Source.id)
        .filter(Item.published_at.isnot(None))
        .filter(Item.published_at >= cutoff)
        .order_by(Item.published_at.desc())
        .limit(limit)
        .all()
    )
    return [
        ItemOut(
            id=item.id,
            title=item.title,
            url=item.url,
            source_name=source.name,
            category=source.category,
            author=item.author,
            summary=item.summary,
            published_at=item.published_at,
            media_type=item.media_type,
        )
        for item, source in rows
    ]


def _public_buttondown_error(exc: ButtondownError) -> str:
    if exc.code == "email_invalid":
        return "Please enter a valid email address."
    if exc.status_code == 422:
        return "Please enter a valid email address."
    if exc.code == "missing_api_key":
        return "Newsletter signup is not configured yet. Please try again later."
    if exc.status_code in {401, 403}:
        return "Newsletter signup is temporarily unavailable. Please try again later."
    return "Newsletter signup failed. Please try again in a moment."


@app.post("/issues/compile", response_model=IssueOut)
def compile_endpoint(
    push: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> IssueOut:
    """Build this week's issue; by default push it to Buttondown as a draft."""
    try:
        issue = compile_issue(db, push=push)
    except ButtondownError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _issue_out(issue)


@app.post("/issues/{issue_id}/send", response_model=IssueOut)
def send_endpoint(issue_id: int, db: Session = Depends(get_db)) -> IssueOut:
    """Approve and send a previously compiled issue."""
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found")
    try:
        issue = send_issue(db, issue)
    except ButtondownError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _issue_out(issue)


@app.post("/subscribers")
def add_subscriber(payload: SubscriberIn) -> dict:
    """Add a subscriber (passthrough to Buttondown)."""
    try:
        result = ButtondownClient().add_subscriber(payload.email)
    except ButtondownError as exc:
        if exc.code == "email_already_exists":
            return {
                "ok": True,
                "already_subscribed": True,
                "message": "That email address is already subscribed.",
            }
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"ok": True, "subscriber": result}


def _issue_out(issue: Issue) -> IssueOut:
    return IssueOut(
        id=issue.id,
        week_start=issue.week_start,
        status=issue.status,
        subject=issue.subject,
        buttondown_email_id=issue.buttondown_email_id,
    )


def _latest_site_items(db: Session, limit: int = 24) -> list[dict]:
    rows = (
        db.query(Item, Source)
        .join(Source, Item.source_id == Source.id)
        .filter(Item.published_at.isnot(None))
        .order_by(Item.published_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "title": item.title,
            "url": item.url,
            "summary": item.summary,
            "published_at": item.published_at,
            "media_type": item.media_type,
            "source_name": source.name,
            "category": source.category,
        }
        for item, source in rows
    ]
