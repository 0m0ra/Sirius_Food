from sqlalchemy.orm import sessionmaker
from app.modules.orders.repository import OrderRepository
from app.modules.orders.service import OrderService

def test_receipt_idempotency(db,cache,tmp_path,monkeypatch):
    import app.tasks.receipts as tasks
    monkeypatch.setattr(tasks,'redis',cache)
    monkeypatch.setattr(tasks,'ARTIFACTS',tmp_path)
    monkeypatch.setattr(tasks,'SessionLocal',sessionmaker(db.get_bind()))
    oid=OrderService(OrderRepository(db)).create_order(1,1,1)
    assert tasks.write_receipt(oid)=='done'
    assert tasks.write_receipt(oid)=='already_done'
    assert len(list(tmp_path.glob('*.pdf')))==1
    assert len(list(tmp_path.glob('*.json')))==2
