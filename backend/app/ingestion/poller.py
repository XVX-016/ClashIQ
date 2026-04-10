from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from celery.utils.log import get_task_logger
from sqlalchemy import select

from backend.app.db.models import War
from backend.app.db.session import AsyncSessionFactory
from backend.app.ingestion.coc_client import ClashOfClansClient
from backend.app.ingestion.ingest import ingest_war
from backend.celery_app import celery_app

logger = get_task_logger(__name__)
fallback_logger = logging.getLogger(__name__)


async def _poll_wars_by_state(state: str) -> list[dict[str, Any]]:
    async with AsyncSessionFactory() as session:
        stmt = select(War.clan_tag).where(War.state == state).distinct()
        if state == "inWar":
            cutoff = datetime.now(timezone.utc) - timedelta(days=2)
            stmt = stmt.where(War.start_time.is_not(None), War.start_time > cutoff)

        result = await session.execute(stmt)
        clan_tags = [row[0] for row in result.all()]
        if not clan_tags:
            return []

        async with ClashOfClansClient() as client:
            results = []
            for clan_tag in clan_tags:
                try:
                    results.append(await ingest_war(clan_tag, session, client=client))
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Failed to poll war for %s in state %s: %s", clan_tag, state, exc)
                    fallback_logger.exception("Polling failed for %s", clan_tag)
                    await session.rollback()
            return results


@celery_app.task(name="backend.app.ingestion.poller.poll_active_wars")
def poll_active_wars() -> list[dict[str, Any]]:
    return asyncio.run(_poll_wars_by_state("inWar"))


@celery_app.task(name="backend.app.ingestion.poller.poll_preparation")
def poll_preparation() -> list[dict[str, Any]]:
    return asyncio.run(_poll_wars_by_state("preparation"))
