import os
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./sirius.db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://sirius:sirius-local-rabbit@localhost:5672/")
JWT_SECRET = os.environ["JWT_SECRET"]
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must have at least 32 characters")
SERVICE_TOKEN = os.environ["SERVICE_TOKEN"]
ENV = os.getenv("ENV", "development")
DELIVERY_ADDRESS = os.getenv("DELIVERY_ADDRESS", "localhost:50051")
