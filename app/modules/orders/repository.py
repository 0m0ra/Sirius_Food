from contextlib import contextmanager
from uuid import uuid4
from sqlalchemy import select
from app.models import Order, User, MenuItem, Outbox
class OrderRepository:
    def __init__(self, db): self.db = db
    @contextmanager
    def transaction(self):
        try:
            yield
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
    def user(self, uid):
        return self.db.scalar(select(User).where(User.id == uid).with_for_update().execution_options(populate_existing=True))
    def item(self, iid): return self.db.get(MenuItem, iid)
    def order(self, oid):
        return self.db.scalar(select(Order).where(Order.id == oid).with_for_update())
    def create(self, **data):
        x = Order(**data); self.db.add(x); self.db.flush(); return x
    def emit(self, topic, data):
        eid = str(uuid4())
        self.db.add(Outbox(id=eid, topic=topic, payload={"event_id": eid, "type": topic, **data}))
