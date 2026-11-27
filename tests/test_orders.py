from contextlib import contextmanager
from types import SimpleNamespace
from decimal import Decimal
import pytest
from sqlalchemy import select,func
from app.models import User,Order,Outbox
from app.modules.orders.service import OrderService
from app.modules.orders.repository import OrderRepository
from app.core.errors import DomainError
class FakeRepository:
    def __init__(self):
        self.u=SimpleNamespace(id=1,balance=Decimal('200'))
        self.i=SimpleNamespace(id=1,price=Decimal('150'),is_available=True)
        self.events=[]
    @contextmanager
    def transaction(self):yield
    def user(self,uid):return self.u
    def item(self,iid):return self.i
    def create(self,**data):return SimpleNamespace(id=10,**data)
    def emit(self,topic,data):self.events.append((topic,data))
def test_service_without_database():
    r=FakeRepository();assert OrderService(r).create_order(1,1,1)==10
    assert r.u.balance==50 and r.events[0][0]=='order.created'
def test_service_insufficient_balance():
    r=FakeRepository()
    with pytest.raises(DomainError):OrderService(r).create_order(1,1,2)
    assert r.u.balance==200 and r.events==[]
def test_rollback_on_outbox_failure(db,monkeypatch):
    r=OrderRepository(db)
    def fail(*a):raise RuntimeError('failure')
    monkeypatch.setattr(r,'emit',fail)
    with pytest.raises(RuntimeError):OrderService(r).create_order(1,1,1)
    assert db.get(User,1).balance==1000
    assert db.scalar(select(func.count()).select_from(Order))==0
def test_payment_and_cancel_idempotency(db):
    s=OrderService(OrderRepository(db));actor=db.get(User,1)
    oid=s.create_order(1,1,1);s.pay(oid,actor);s.pay(oid,actor)
    assert actor.balance==850
    assert db.scalar(select(func.count()).select_from(Outbox).where(Outbox.topic=='order.paid'))==1
    other=s.create_order(1,1,1);s.cancel(other,actor);s.cancel(other,actor)
    assert actor.balance==850
