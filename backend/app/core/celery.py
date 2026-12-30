from celery import Celery
from celery.schedules import crontab
from app.core.config import settings


celery_app = Celery(
    "cozy_player",
    broker=settings.CELERY_BROKER_URL,
    include=[
        "app.tasks.auth",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
)

celery_app.conf.beat_schedule = {
    "daily-refresh-token-cleanup": {
        "task": "auth.cleanup_refresh_tokens",
        "schedule": crontab(
            hour=3,
            minute=0,
        ),
    },
}