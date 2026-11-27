import os
from sqlalchemy import create_engine, Column, Integer, String, select
from sqlalchemy.orm import DeclarativeBase, sessionmaker
class Base(DeclarativeBase): pass
class Delivery(Base):
    __tablename__ = "deliveries"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, unique=True, nullable=False)
    courier_id = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="pending")
class Seen(Base):
    __tablename__ = "seen_events"
    event_id = Column(String, primary_key=True)
url = os.getenv("DELIVERY_DATABASE_URL", "sqlite:///./delivery.db")
engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)
def initialize(): Base.metadata.create_all(engine)
def accept_event(event):
    # Separate delivery DB. An unassigned delivery can be assigned later through gRPC.
    with Session.begin() as db:
        if db.get(Seen, event["event_id"]): return
        if not db.scalar(select(Delivery).where(Delivery.order_id == event["order_id"])):
            db.add(Delivery(order_id=event["order_id"], status="pending"))
        db.add(Seen(event_id=event["event_id"]))
