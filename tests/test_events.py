import json
import pytest
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select,func
from app.workers.consumer import validate,kitchen
from app.models import KitchenOrder,ProcessedEvent
def test_consumer_idempotent(db,monkeypatch):
    import app.workers.consumer as consumer
    monkeypatch.setattr(consumer,'SessionLocal',sessionmaker(db.get_bind()))
    event=validate(json.dumps({'event_id':'e1','type':'order.paid','order_id':1}))
    kitchen(event);kitchen(event)
    assert db.scalar(select(func.count()).select_from(KitchenOrder))==1
    assert db.scalar(select(func.count()).select_from(ProcessedEvent))==1
@pytest.mark.parametrize('payload',['oops','[]','{}','{"event_id":"e1","order_id":true,"type":"order.paid"}'])
def test_bad_events(payload):
    with pytest.raises((ValueError,TypeError)):validate(payload)
ц