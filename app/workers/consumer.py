import asyncio
import json
import logging
import sys
from sqlalchemy.exc import IntegrityError
from app.core.rabbitmq import connect, topology
from app.database import SessionLocal
from app.models import ProcessedEvent, KitchenOrder
log = logging.getLogger(__name__)
def validate(body):
    event = json.loads(body)
    if not isinstance(event, dict): raise ValueError("Object required")
    if not isinstance(event.get("event_id"), str) or not event["event_id"]: raise ValueError("event_id required")
    if type(event.get("order_id")) is not int or event["order_id"] <= 0: raise ValueError("Positive order_id required")
    if event.get("type") != "order.paid": raise ValueError("Unexpected event type")
    return event
def kitchen(event):
    with SessionLocal.begin() as db:
        key = "kitchen:" + event["event_id"]
        if db.get(ProcessedEvent, key): return
        if not db.get(KitchenOrder, event["order_id"]): db.add(KitchenOrder(order_id=event["order_id"]))
        db.add(ProcessedEvent(key=key))
async def run(name):
    if name not in ["kitchen", "delivery"]: raise ValueError("Unknown consumer")
    if name == "delivery":
        from delivery.store import initialize, accept_event
        initialize()
    handler = kitchen if name == "kitchen" else accept_event
    connection = await connect()
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        _, queues = await topology(channel)
        async with queues[name].iterator() as messages:
            async for message in messages:
                try:
                    event = validate(message.body)
                except (ValueError, TypeError):
                    await message.reject(requeue=False); continue
                # Finite local retry; poison messages go to DLQ after three failures.
                for attempt in range(3):
                    try:
                        await asyncio.to_thread(handler, event)
                        await message.ack(); break
                    except Exception:
                        log.exception("Consumer attempt failed")
                        if attempt == 2: await message.reject(requeue=False)
                        else: await asyncio.sleep(2 ** attempt)
if __name__ == "__main__": asyncio.run(run(sys.argv[1]))
