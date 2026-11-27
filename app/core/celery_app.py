from celery import Celery
from app.core.config import REDIS_URL
celery_app = Celery("sirius_food", broker=REDIS_URL, backend=REDIS_URL, include=["app.tasks.receipts"])
celery_app.conf.update(task_acks_late=True, task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1, task_track_started=True,
    task_serializer="json", accept_content=["json"], result_serializer="json",
    broker_transport_options={"visibility_timeout": 3600},
    beat_schedule={"cleanup-every-minute": {"task": "app.tasks.receipts.cleanup", "schedule": 60.0}})
