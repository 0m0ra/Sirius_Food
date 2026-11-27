from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import ENV
from app.core.errors import DomainError
from app.database import SessionLocal
from app.modules.menu.repository import MenuRepository
from app.modules.users.router import router as users
from app.modules.menu.router import router as menu
from app.modules.orders.router import router as orders
from app.modules.delivery.router import router as delivery
@asynccontextmanager
async def lifespan(app):
    # Warm-up is synchronous startup work, before requests are accepted.
    with SessionLocal() as db: MenuRepository(db).get_all()
    yield
app = FastAPI(title="Сириус.Еда", lifespan=lifespan,
              docs_url=None if ENV == "production" else "/docs",
              redoc_url=None, openapi_url=None if ENV == "production" else "/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type"])
@app.exception_handler(DomainError)
async def domain_error(request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})
for r in [users, menu, orders, delivery]: app.include_router(r)
@app.get("/health")
def health(): return {"status": "ok"}
