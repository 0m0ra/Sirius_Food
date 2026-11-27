import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete
from reportlab.pdfgen import canvas
from app.core.celery_app import celery_app
from app.core.redis import redis
from app.database import SessionLocal
from app.models import TaskLog, Order
ARTIFACTS = Path(os.getenv("ARTIFACTS_DIR", "artifacts"))
def write_receipt(order_id):
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    key = f"receipt:{order_id}"
    # Shared lock serializes duplicate executions; final files have deterministic names.
    with redis.lock(key + ":lock", timeout=120, blocking_timeout=5):
        with SessionLocal() as db:
            if db.get(TaskLog, key): return "already_done"
            order = db.get(Order, order_id)
            if not order: raise ValueError("Order not found")
            if os.getenv("DEMO_FAIL_ORDER_ID") == str(order_id): raise OSError("Simulated provider failure")
            fd, temporary = tempfile.mkstemp(suffix=".pdf", dir=ARTIFACTS)
            os.close(fd)
            try:
                c = canvas.Canvas(temporary)
                c.drawString(60, 780, f"Sirius.Food - Receipt #{order_id}")
                c.drawString(60, 750, f"Total: {order.total} RUB")
                c.save(); os.replace(temporary, ARTIFACTS / f"receipt-{order_id}.pdf")
            finally:
                Path(temporary).unlink(missing_ok=True)
            # Local provider emulator: idempotent by order ID, no real SMS/email is sent.
            for channel in ["email", "sms"]:
                (ARTIFACTS / f"{channel}-{order_id}.json").write_text(json.dumps({
                    "idempotency_key": f"{channel}:{order_id}", "order_id": order_id,
                    "message": "Order accepted", "provider": "local-emulator"}))
            db.add(TaskLog(key=key)); db.commit()
    return "done"
@celery_app.task(bind=True, max_retries=3, name="app.tasks.receipts.receipt")
def receipt(self, order_id):
    try: return write_receipt(order_id)
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            # Explicit application DLQ in Redis; this is not RabbitMQ's dead-letter mechanism.
            redis.lpush("dlq", json.dumps({"task": "receipt", "order_id": order_id, "error": str(exc)}))
            raise
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
@celery_app.task(name="app.tasks.receipts.cleanup")
def cleanup():
    with SessionLocal.begin() as db:
        result = db.execute(delete(TaskLog).where(TaskLog.created_at < datetime.now(timezone.utc) - timedelta(days=30)))
        return result.rowcount
