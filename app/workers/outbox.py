import asyncio
import json
import logging
import aio_pika
from sqlalchemy import select
from app.core.rabbitmq import connect, topology
from app.database import SessionLocal
from app.models import Outbox
from app.tasks.receipts import receipt
log = logging.getLogger(__name__)
async def run():
    while True:
        try:
            connection = await connect()
            async with connection:
                channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
                exchange, _ = await topology(channel)
                while True:
                    with SessionLocal.begin() as db:
                        rows = list(db.scalars(select(Outbox).where(Outbox.published.is_(False))
                            .order_by(Outbox.created_at).limit(50).with_for_update(skip_locked=True)))
                        for row in rows:
                            if row.topic == "order.created":
                                receipt.apply_async(args=[row.payload["order_id"]], task_id=row.id)
                            else:
                                await exchange.publish(aio_pika.Message(
                                    body=json.dumps(row.payload).encode(), message_id=row.id,
                                    content_type="application/json", delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                                    routing_key=row.topic, mandatory=True, timeout=5)
                            row.published = True
                    await asyncio.sleep(1)
        except Exception:
            log.exception("Outbox publication failed; pending rows retained")
            await asyncio.sleep(3)
if __name__ == "__main__": asyncio.run(run())
