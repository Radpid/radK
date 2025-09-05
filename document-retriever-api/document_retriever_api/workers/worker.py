from celery import Celery
from document_retriever_api.core.config import settings

celery_app = Celery(
    "document_loading",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["document_retriever_api.services.tasks.tasks"]
)

# Celery configuration
celery_app.conf.update(
    task_routes={"document_retriever_api.services.tasks.tasks.*": {"queue": "documents"}},
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    task_acks_late=True,  # Enable late acknowledgment for better cancellation support
    worker_disable_rate_limits=True,  # Disable rate limits for better cancellation handling
    beat_schedule_filename=".celery/celerybeat-schedule",  # Store beat schedule in .celery directory
)
