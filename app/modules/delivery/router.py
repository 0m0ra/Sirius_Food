from fastapi import APIRouter, Depends
from app.database import get_db
from app.schemas import Assign
from app.core.dependencies import get_current_user, require_role
from app.modules.orders.repository import OrderRepository
from .repository import DeliveryGrpcClient
from .service import DeliveryService
router = APIRouter(prefix="/delivery", tags=["delivery"])
def service(db=Depends(get_db)): return DeliveryService(DeliveryGrpcClient(), OrderRepository(db))
@router.post("/assign")
def assign(p: Assign, u=Depends(require_role("admin")), s=Depends(service)):
    return s.assign(p.order_id, p.courier_id, u)
@router.get("/{order_id}")
def get(order_id: int, u=Depends(get_current_user), s=Depends(service)):
    return s.get(order_id, u)
@router.post("/{order_id}/complete")
def complete(order_id: int, u=Depends(require_role("courier", "admin")), s=Depends(service)):
    return s.complete(order_id, u)
