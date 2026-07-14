"""Weekly background scheduler: ingest feeds, then compile + push a draft."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import settings
from .database import SessionLocal
from .ingest import ingest_all
from .service import compile_issue
from .sources import sync_sources

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone=settings.timezone)


def weekly_job() -> None:
    """Run the full pipeline once: ingest everything, then compile + push a draft."""
    db = SessionLocal()
    try:
        logger.info("Weekly job: syncing sources and ingesting feeds")
        sync_sources(db)
        ingest_all(db)
        logger.info("Weekly job: compiling issue and pushing draft")
        compile_issue(db, push=True)
    except Exception:  # noqa: BLE001 - never let the scheduler thread die
        logger.exception("Weekly job failed")
    finally:
        db.close()


def start_scheduler() -> None:
    if scheduler.running:
        return
    scheduler.add_job(
        weekly_job,
        CronTrigger(
            day_of_week=settings.schedule_day,
            hour=settings.schedule_hour,
            minute=0,
        ),
        id="weekly_newsletter",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        "Scheduler started: %s at %02d:00 (%s)",
        settings.schedule_day,
        settings.schedule_hour,
        settings.timezone,
    )
