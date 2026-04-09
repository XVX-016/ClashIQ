from dotenv import load_dotenv
from celery import Celery

from backend.app.settings import get_settings

load_dotenv()

settings = get_settings()

celery_app = Celery(
    "clashiq",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["backend.app.ingestion.poller"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "poll-active-wars": {
            "task": "backend.app.ingestion.poller.poll_active_wars",
            "schedule": 30.0,
        },
        "poll-preparation-wars": {
            "task": "backend.app.ingestion.poller.poll_preparation",
            "schedule": 300.0,
        },
    },
)
