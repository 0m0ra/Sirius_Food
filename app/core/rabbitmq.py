import aio_pika
from app.core.config import RABBITMQ_URL
async def connect(): return await aio_pika.connect_robust(RABBITMQ_URL)
async def topology(channel):
    exchange = await channel.declare_exchange("sirius_events", aio_pika.ExchangeType.TOPIC, durable=True)
    dlx = await channel.declare_exchange("sirius_dlx", aio_pika.ExchangeType.DIRECT, durable=True)
    queues = {}
    for name in ["kitchen", "delivery"]:
        dead = await channel.declare_queue(name + "_dlq", durable=True)
        await dead.bind(dlx, routing_key=name)
        queue = await channel.declare_queue(name + "_queue", durable=True, arguments={
            "x-dead-letter-exchange": "sirius_dlx", "x-dead-letter-routing-key": name})
        await queue.bind(exchange, routing_key="order.paid")
        queues[name] = queue
    # cancelled events are retained for review even though no bonus saga is selected.
    audit = await channel.declare_queue("audit_queue", durable=True)
    await audit.bind(exchange, routing_key="order.#")
    return exchange, queues
