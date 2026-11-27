from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, Numeric, ForeignKey, JSON, DateTime
from app.database import Base
def now():
    return datetime.now(timezone.utc)
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default="student")
    balance = Column(Numeric(12, 2), nullable=False, default=0)
class MenuItem(Base):
    __tablename__ = "menu_items"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    price = Column(Numeric(12, 2), nullable=False)
    category_id = Column(Integer, nullable=False, default=1)
    is_available = Column(Boolean, nullable=False, default=True)
class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    user_id = Column(ForeignKey("users.id"), nullable=False)
    item_id = Column(ForeignKey("menu_items.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    total = Column(Numeric(12, 2), nullable=False)
    status = Column(String, nullable=False, default="processing")
class Outbox(Base):
    __tablename__ = "outbox"
    id = Column(String, primary_key=True)
    topic = Column(String, nullable=False)
    payload = Column(JSON, nullable=False)
    published = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=now)
class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    key = Column(String, primary_key=True)
class KitchenOrder(Base):
    __tablename__ = "kitchen_orders"
    order_id = Column(Integer, primary_key=True)
    status = Column(String, default="queued")
class TaskLog(Base):
    __tablename__ = "task_logs"
    key = Column(String, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=now)
