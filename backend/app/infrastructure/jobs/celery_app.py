"""
Celery Application — Async analysis worker configuration.
"""
from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "ai_review",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.infrastructure.jobs.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,        # Only ack after successful completion
    worker_prefetch_multiplier=1,  # One task at a time per worker (AI calls are heavy)
    task_soft_time_limit=120,   # 2 minutes soft limit
    task_time_limit=180,        # 3 minutes hard limit
    task_routes={
        "app.infrastructure.jobs.tasks.run_analysis": {"queue": "analysis"},
    },
)
