from fastapi import APIRouter, Depends
from app.database import get_db
from app.schemas import ItemWrite
from app.core.dependencies import require_role
from .repository import MenuRepository
from .service import MenuService
router = APIRouter(prefix="/menu", tags=["menu"])
def service(db=Depends(get_db)): return MenuService(MenuRepository(db))
@router.get("/items")
def items(s=Depends(service)): return s.all()
@router.get("/items/{item_id}")
def item(item_id: int, s=Depends(service)): return s.get(item_id)
@router.get("/categories/{category_id}")
def category(category_id: int, s=Depends(service)): return s.all(category_id)
@router.post("/items", status_code=201)
def create(p: ItemWrite, user=Depends(require_role("admin", "cook")), s=Depends(service)):
    return s.save(p.model_dump())
@router.put("/items/{item_id}")
def update(item_id: int, p: ItemWrite, user=Depends(require_role("admin", "cook")), s=Depends(service)):
    return s.save(p.model_dump(), item_id)
