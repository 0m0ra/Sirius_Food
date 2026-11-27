from fastapi import APIRouter, Depends
from sqlalchemy import select
from app.database import get_db
from app.models import KitchenOrder
from app.schemas import OrderCreate
from app.core.dependencies import get_current_user, require_role
from .repository import OrderRepository
from .service import OrderService
router = APIRouter()
def service(db=Depends(get_db)): return OrderService(OrderRepository(db))
@router.post("/orders/create")
def create(p: OrderCreate, u=Depends(get_current_user), s=Depends(service)):
    return {"status": "success", "order_id": s.create_order(u.id, p.item_id, p.quantity)}
@router.post("/orders/{order_id}/pay")
def pay(order_id: int, u=Depends(get_current_user), s=Depends(service)):
    s.pay(order_id, u); return {"status": "paid"}
@router.post("/orders/{order_id}/cancel")
def cancel(order_id: int, u=Depends(get_current_user), s=Depends(service)):
    s.cancel(order_id, u); return {"status": "cancelled"}
@router.get("/kitchen/orders")
def kitchen(u=Depends(require_role("admin", "cook")), db=Depends(get_db)):
    return [{"order_id": x.order_id, "status": x.status} for x in db.scalars(select(KitchenOrder))]
