# Весь код проекта с пояснениями

Исполняемые файлы лежат рядом в исходной структуре каталогов. Этот документ позволяет читать реализацию подряд. Начало работы: README.md. Автоматически сгенерированные delivery_pb2.py и delivery_pb2_grpc.py, а также lockfile включены в архив, но не дублируются в этом тексте.


## .dockerignore

Конфигурация зависимостей, сборки или тестового запуска; используется командами из README.

```text
.env
.git
.venv
**/__pycache__
frontend/node_modules
frontend/.next
*.db
artifacts
```


## .env.example

Конфигурация зависимостей, сборки или тестового запуска; используется командами из README.

```text
JWT_SECRET=replace-with-at-least-32-random-characters
SERVICE_TOKEN=replace-with-a-separate-service-secret
POSTGRES_PASSWORD=sirius-local-db
RABBIT_PASSWORD=sirius-local-rabbit
SEED_PASSWORD=Student-demo-2026!
ENV=development
```


## .github/workflows/tests.yml

Пример CI для backend-тестов и production-сборки frontend.

```yaml
name: tests
on: [push, pull_request]
jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install -r requirements.txt
      - run: python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/delivery.proto
      - run: pytest -q
  frontend:
    runs-on: ubuntu-latest
    defaults:
      run: {working-directory: frontend}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: '22'}
      - run: npm ci
      - run: npm run build
```


## .gitignore

Конфигурация зависимостей, сборки или тестового запуска; используется командами из README.

```text
.env
.venv/
__pycache__/
*.db
node_modules/
.next/
artifacts/
.pytest_cache/
```


## Dockerfile

Установка Python-зависимостей и генерация gRPC-кода внутри образа.

```text
FROM python:3.12-slim
WORKDIR /code
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/delivery.proto
ENV PYTHONPATH=/code PYTHONUNBUFFERED=1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```


## app/core/celery_app.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
from celery import Celery
from app.core.config import REDIS_URL
celery_app = Celery("sirius_food", broker=REDIS_URL, backend=REDIS_URL, include=["app.tasks.receipts"])
celery_app.conf.update(task_acks_late=True, task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1, task_track_started=True,
    task_serializer="json", accept_content=["json"], result_serializer="json",
    broker_transport_options={"visibility_timeout": 3600},
    beat_schedule={"cleanup-every-minute": {"task": "app.tasks.receipts.cleanup", "schedule": 60.0}})
```


## app/core/config.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
import os
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./sirius.db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://sirius:sirius-local-rabbit@localhost:5672/")
JWT_SECRET = os.environ["JWT_SECRET"]
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must have at least 32 characters")
SERVICE_TOKEN = os.environ["SERVICE_TOKEN"]
ENV = os.getenv("ENV", "development")
DELIVERY_ADDRESS = os.getenv("DELIVERY_ADDRESS", "localhost:50051")
```


## app/core/dependencies.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from app.database import get_db
from app.models import User
from app.core.security import decode
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login")
def get_current_user(value=Depends(oauth2), db=Depends(get_db)):
    try:
        user = db.get(User, int(decode(value)["sub"]))
    except (jwt.InvalidTokenError, ValueError, KeyError):
        user = None
    if user is None:
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    return user
def require_role(*roles):
    def check(user=Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(403, "Role not allowed")
        return user
    return check
```


## app/core/errors.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
class DomainError(Exception):
    status = 400
class NotFound(DomainError):
    status = 404
class Forbidden(DomainError):
    status = 403
class Conflict(DomainError):
    status = 409
class Unavailable(DomainError):
    status = 503
```


## app/core/rabbitmq.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
import aio_pika
from app.core.config import RABBITMQ_URL
async def connect(): return await aio_pika.connect_robust(RABBITMQ_URL)
async def topology(channel):
    exchange = await channel.declare_exchange("sirius_events", aio_pika.ExchangeType.TOPIC, durable=True)
    dlx = await channel.declare_exchange("sirius_dlx", aio_pika.ExchangeType.DIRECT, durable=True)
    queues = {}
    for name in ["kitchen", "delivery"]:
        dead = await channel.declare_queue(name + "_dlq", durable=True)
        await dead.bind(dlx, routing_key=name)
        queue = await channel.declare_queue(name + "_queue", durable=True, arguments={
            "x-dead-letter-exchange": "sirius_dlx", "x-dead-letter-routing-key": name})
        await queue.bind(exchange, routing_key="order.paid")
        queues[name] = queue
    # cancelled events are retained for review even though no bonus saga is selected.
    audit = await channel.declare_queue("audit_queue", durable=True)
    await audit.bind(exchange, routing_key="order.#")
    return exchange, queues
```


## app/core/rate_limit.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
import hashlib
from redis.exceptions import RedisError
from fastapi import HTTPException
from app.core.redis import redis
SCRIPT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return n
"""
def check_login(ip, username):
    # IP and account limits are independent: changing usernames does not bypass IP protection.
    keys = ["login:ip:" + ip, "login:user:" + hashlib.sha256(username.lower().encode()).hexdigest()]
    try:
        counts = [int(redis.eval(SCRIPT, 1, key, 60)) for key in keys]
    except RedisError:
        raise HTTPException(503, "Login limiter unavailable")
    if counts[0] > 30 or counts[1] > 5:
        raise HTTPException(429, "Too many login attempts", headers={"Retry-After": "60"})
```


## app/core/redis.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
from redis import Redis
from app.core.config import REDIS_URL
redis = Redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=2, socket_connect_timeout=2)
```


## app/core/security.py

Настройки и внешние механизмы приложения: аутентификация, ограничения запросов, брокеры и обработка ошибок.

```python
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from app.core.config import JWT_SECRET
def hash_password(password):
    raw = password.encode()
    if len(raw) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()
def verify_password(password, hashed):
    return len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(), hashed.encode())
def token(user_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=30),
                       "iss": "sirius-food", "aud": "sirius-api"}, JWT_SECRET, algorithm="HS256")
def decode(value):
    return jwt.decode(value, JWT_SECRET, algorithms=["HS256"], issuer="sirius-food",
                      audience="sirius-api", options={"require": ["sub", "exp", "iat"]})
```


## app/database.py

Создание engine, фабрики сессий и FastAPI dependency. SQLite допускается для тестов.

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import DATABASE_URL
class Base(DeclarativeBase):
    pass
engine = create_engine(DATABASE_URL, pool_pre_ping=True,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(engine, expire_on_commit=False)
def get_db():
    with SessionLocal() as db:
        yield db
```


## app/main.py

Сборка приложения, прогрев меню, CORS, подключение роутеров и единая трансляция доменных ошибок.

```python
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
```


## app/models.py

SQL-модели монолита: пользователи, блюда, заказы, журнал задач, outbox и дедупликация кухни.

```python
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
```


## app/modules/delivery/repository.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
import grpc
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
from app.core.config import DELIVERY_ADDRESS, SERVICE_TOKEN
from app.core.errors import NotFound, Conflict, Unavailable, DomainError
class DeliveryGrpcClient:
    def call(self, method, request):
        try:
            with grpc.insecure_channel(DELIVERY_ADDRESS) as channel:
                return getattr(rpc.DeliveryServiceStub(channel), method)(request, timeout=3,
                    metadata=(("x-service-token", SERVICE_TOKEN),))
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.NOT_FOUND: raise NotFound("Delivery not found")
            if e.code() in [grpc.StatusCode.ALREADY_EXISTS, grpc.StatusCode.ABORTED]: raise Conflict(e.details())
            if e.code() in [grpc.StatusCode.FAILED_PRECONDITION, grpc.StatusCode.INVALID_ARGUMENT]: raise DomainError(e.details())
            raise Unavailable("Delivery service unavailable")
    def get(self, oid):
        x = self.call("GetDelivery", pb.GetDeliveryRequest(order_id=oid))
        return {"id": x.id, "courier_id": x.courier_id, "status": x.status}
    def assign(self, oid, cid):
        x = self.call("AssignCourier", pb.AssignCourierRequest(order_id=oid, courier_id=cid))
        return {"delivery_id": x.delivery_id, "status": x.status}
    def complete(self, did):
        x = self.call("CompleteDelivery", pb.CompleteDeliveryRequest(delivery_id=did))
        return {"status": x.status}
```


## app/modules/delivery/router.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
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
```


## app/modules/delivery/service.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
from typing import Protocol
from app.core.errors import Forbidden, NotFound, Conflict
class DeliveryPort(Protocol):
    def get(self, oid): ...
    def assign(self, oid, cid): ...
    def complete(self, did): ...
class DeliveryService:
    def __init__(self, client: DeliveryPort, orders): self.client, self.orders = client, orders
    def get(self, oid, actor):
        order = self.orders.order(oid)
        if not order: raise NotFound("Order not found")
        if actor.role not in ("admin", "courier") and order.user_id != actor.id:
            raise Forbidden("Another user's delivery")
        data = self.client.get(oid)
        if actor.role == "courier" and data["courier_id"] != actor.id:
            raise Forbidden("Another courier's delivery")
        return data
    def assign(self, oid, cid, actor):
        if actor.role != "admin": raise Forbidden("Admin required")
        order, courier = self.orders.order(oid), self.orders.user(cid)
        if not order or not courier: raise NotFound("Order or courier not found")
        if courier.role != "courier": raise Conflict("User is not a courier")
        if order.status != "paid": raise Conflict("Order must be paid")
        return self.client.assign(oid, cid)
    def complete(self, oid, actor):
        if actor.role not in ("courier", "admin"): raise Forbidden("Courier required")
        data = self.get(oid, actor)
        return self.client.complete(data["id"])
```


## app/modules/menu/repository.py

Cache-Aside реализован рядом с SQL. При промахе выполняются lock и повторная проверка; запись инвалидирует общий кеш и категории.

```python
import json
import logging
import os
from sqlalchemy import select
from redis.exceptions import RedisError, LockError
from app.models import MenuItem
from app.core.errors import NotFound, Unavailable
from app.core.redis import redis
log = logging.getLogger(__name__)
def serialize(x):
    return {"id": x.id, "name": x.name, "price": str(x.price),
            "category_id": x.category_id, "is_available": x.is_available}
class MenuRepository:
    def __init__(self, db, cache=None):
        self.db, self.cache = db, cache if cache is not None else redis
    def _query(self, category=None):
        q = select(MenuItem).order_by(MenuItem.id)
        if category is not None: q = q.where(MenuItem.category_id == category)
        return [serialize(x) for x in self.db.scalars(q)]
    def get_all(self, category=None):
        if os.getenv("CACHE_ENABLED", "1") == "0": return self._query(category)
        key = "menu:all" if category is None else f"menu:category:{category}"
        try:
            cached = self.cache.get(key)
            if cached is not None: return json.loads(cached)
            # Same lock used by writers: an old reader cannot repopulate after invalidation.
            with self.cache.lock("menu:lock", timeout=30, blocking_timeout=5):
                cached = self.cache.get(key)
                if cached is not None: return json.loads(cached)
                data = self._query(category)
                self.cache.setex(key, 300 if category is None else 600, json.dumps(data))
                return data
        except LockError:
            raise Unavailable("Menu is being refreshed, retry shortly")
        except RedisError:
            log.warning("Redis unavailable; menu read falls back to DB")
            return self._query(category)
    def get(self, item_id):
        x = self.db.get(MenuItem, item_id)
        if x is None: raise NotFound("Menu item not found")
        return serialize(x)
    def save(self, data, item_id=None):
        # Fail closed for menu writes while cache is unreachable: do not leave stale keys.
        try:
            with self.cache.lock("menu:lock", timeout=30, blocking_timeout=5):
                x = self.db.get(MenuItem, item_id) if item_id else MenuItem()
                if x is None: raise NotFound("Menu item not found")
                old_category = x.category_id
                for key, value in data.items(): setattr(x, key, value)
                self.db.add(x)
                self.db.commit()
                keys = ["menu:all", f"menu:category:{x.category_id}"]
                if old_category is not None: keys.append(f"menu:category:{old_category}")
                self.cache.delete(*keys)
                return serialize(x)
        except (RedisError, LockError):
            raise Unavailable("Menu cache unavailable; read back item before retrying write")
```


## app/modules/menu/router.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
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
```


## app/modules/menu/service.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
from typing import Protocol
from decimal import Decimal
from app.core.errors import DomainError
class MenuPort(Protocol):
    def get_all(self, category=None): ...
    def get(self, item_id): ...
    def save(self, data, item_id=None): ...
class MenuService:
    def __init__(self, repository: MenuPort): self.repository = repository
    def all(self, category=None): return self.repository.get_all(category)
    def get(self, item_id): return self.repository.get(item_id)
    def save(self, data, item_id=None):
        if Decimal(data["price"]) <= 0: raise DomainError("Price must be positive")
        return self.repository.save(data, item_id)
```


## app/modules/orders/repository.py

SQL-реализация порта заказов. Блокировка пользователя сериализует списания в PostgreSQL; ошибки откатывают транзакцию.

```python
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
```


## app/modules/orders/router.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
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
```


## app/modules/orders/service.py

Бизнес-сценарии заказа. Транзакция объединяет списание, запись заказа и outbox. Повторная оплата/отмена проверяют статус.

```python
from typing import Protocol
from app.core.errors import DomainError, NotFound, Forbidden, Conflict
class OrdersPort(Protocol):
    def transaction(self): ...
    def user(self, uid): ...
    def item(self, iid): ...
    def order(self, oid): ...
    def create(self, **data): ...
    def emit(self, topic, data): ...
class OrderService:
    def __init__(self, repository: OrdersPort): self.repository = repository
    def create_order(self, user_id, item_id, quantity):
        if quantity <= 0: raise DomainError("Quantity must be positive")
        r = self.repository
        with r.transaction():
            user, item = r.user(user_id), r.item(item_id)
            if not user or not item: raise NotFound("User or dish not found")
            if not item.is_available: raise DomainError("Dish unavailable")
            total = item.price * quantity
            if user.balance < total: raise DomainError("Insufficient balance")
            user.balance -= total
            order = r.create(user_id=user.id, item_id=item.id, quantity=quantity, total=total, status="processing")
            r.emit("order.created", {"order_id": order.id, "user_id": user.id, "total": str(total)})
            return order.id
    def owned(self, order, actor):
        if order is None: raise NotFound("Order not found")
        if order.user_id != actor.id and actor.role != "admin": raise Forbidden("Another user's order")
    def pay(self, order_id, actor):
        r = self.repository
        with r.transaction():
            order = r.order(order_id); self.owned(order, actor)
            if order.status == "paid": return
            if order.status != "processing": raise Conflict("Order cannot be paid")
            # Funds were reserved/debited at create. Do not debit them a second time.
            order.status = "paid"
            r.emit("order.paid", {"order_id": order.id, "user_id": order.user_id, "total": str(order.total)})
    def cancel(self, order_id, actor):
        r = self.repository
        with r.transaction():
            order = r.order(order_id); self.owned(order, actor)
            if order.status == "cancelled": return
            if order.status != "processing": raise Conflict("Only unconfirmed orders can be cancelled")
            r.user(order.user_id).balance += order.total
            order.status = "cancelled"
            r.emit("order.cancelled", {"order_id": order.id})
```


## app/modules/users/repository.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models import User
from app.core.errors import Conflict
class UserRepository:
    def __init__(self, db): self.db = db
    def by_email(self, email):
        return self.db.scalar(select(User).where(User.email == email))
    def create(self, name, email, hashed):
        user = User(name=name, email=email, password_hash=hashed, role="student", balance=0)
        self.db.add(user)
        try: self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Email already registered")
        return user
```


## app/modules/users/router.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from app.database import get_db
from app.schemas import Register
from app.core.dependencies import get_current_user
from app.core.security import hash_password, verify_password, token
from app.core.rate_limit import check_login
from .repository import UserRepository
from .service import UserService
router = APIRouter()
def public(user):
    return {"id": user.id, "name": user.name, "email": user.email,
            "role": user.role, "balance": str(user.balance)}
@router.post("/users/register", status_code=201)
def register(p: Register, db=Depends(get_db)):
    return public(UserService(UserRepository(db), hash_password).register(p.name, str(p.email), p.password))
@router.post("/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)):
    check_login(request.client.host if request.client else "unknown", form.username)
    user = UserRepository(db).by_email(form.username.lower())
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return {"access_token": token(user.id), "token_type": "bearer"}
@router.get("/users/me")
def me(user=Depends(get_current_user)):
    return public(user)
```


## app/modules/users/service.py

Модуль приложения: router принимает HTTP, service проверяет правила, repository обращается к внешним системам.

```python
from typing import Protocol
from app.core.errors import Conflict
class UsersPort(Protocol):
    def by_email(self, email): ...
    def create(self, name, email, hashed): ...
class UserService:
    def __init__(self, repository: UsersPort, hasher):
        self.repository, self.hasher = repository, hasher
    def register(self, name, email, password):
        email = email.lower()
        if self.repository.by_email(email):
            raise Conflict("Email already registered")
        return self.repository.create(name, email, self.hasher(password))
```


## app/schemas.py

Техническая валидация запросов. Запрещён user_id в заказе и повышение роли через регистрацию.

```python
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
class Register(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    @field_validator("password")
    @classmethod
    def password_bytes(cls, v):
        if len(v.encode()) > 72:
            raise ValueError("Maximum 72 UTF-8 bytes")
        return v
class ItemWrite(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category_id: int = Field(default=1, gt=0)
    is_available: bool = True
class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)
class Assign(BaseModel):
    order_id: int = Field(gt=0)
    courier_id: int = Field(gt=0)
```


## app/tasks/receipts.py

Обработка вне HTTP-запроса: локальный PDF/уведомления, повторные попытки и периодическая очистка.

```python
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete
from reportlab.pdfgen import canvas
from app.core.celery_app import celery_app
from app.core.redis import redis
from app.database import SessionLocal
from app.models import TaskLog, Order
ARTIFACTS = Path(os.getenv("ARTIFACTS_DIR", "artifacts"))
def write_receipt(order_id):
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    key = f"receipt:{order_id}"
    # Shared lock serializes duplicate executions; final files have deterministic names.
    with redis.lock(key + ":lock", timeout=120, blocking_timeout=5):
        with SessionLocal() as db:
            if db.get(TaskLog, key): return "already_done"
            order = db.get(Order, order_id)
            if not order: raise ValueError("Order not found")
            if os.getenv("DEMO_FAIL_ORDER_ID") == str(order_id): raise OSError("Simulated provider failure")
            fd, temporary = tempfile.mkstemp(suffix=".pdf", dir=ARTIFACTS)
            os.close(fd)
            try:
                c = canvas.Canvas(temporary)
                c.drawString(60, 780, f"Sirius.Food - Receipt #{order_id}")
                c.drawString(60, 750, f"Total: {order.total} RUB")
                c.save(); os.replace(temporary, ARTIFACTS / f"receipt-{order_id}.pdf")
            finally:
                Path(temporary).unlink(missing_ok=True)
            # Local provider emulator: idempotent by order ID, no real SMS/email is sent.
            for channel in ["email", "sms"]:
                (ARTIFACTS / f"{channel}-{order_id}.json").write_text(json.dumps({
                    "idempotency_key": f"{channel}:{order_id}", "order_id": order_id,
                    "message": "Order accepted", "provider": "local-emulator"}))
            db.add(TaskLog(key=key)); db.commit()
    return "done"
@celery_app.task(bind=True, max_retries=3, name="app.tasks.receipts.receipt")
def receipt(self, order_id):
    try: return write_receipt(order_id)
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            # Explicit application DLQ in Redis; this is not RabbitMQ's dead-letter mechanism.
            redis.lpush("dlq", json.dumps({"task": "receipt", "order_id": order_id, "error": str(exc)}))
            raise
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
@celery_app.task(name="app.tasks.receipts.cleanup")
def cleanup():
    with SessionLocal.begin() as db:
        result = db.execute(delete(TaskLog).where(TaskLog.created_at < datetime.now(timezone.utc) - timedelta(days=30)))
        return result.rowcount
```


## app/workers/consumer.py

Два подписчика используют общий транспортный цикл. Схема события проверяется до бизнес-обработки, ack следует после commit.

```python
import asyncio
import json
import logging
import sys
from sqlalchemy.exc import IntegrityError
from app.core.rabbitmq import connect, topology
from app.database import SessionLocal
from app.models import ProcessedEvent, KitchenOrder
log = logging.getLogger(__name__)
def validate(body):
    event = json.loads(body)
    if not isinstance(event, dict): raise ValueError("Object required")
    if not isinstance(event.get("event_id"), str) or not event["event_id"]: raise ValueError("event_id required")
    if type(event.get("order_id")) is not int or event["order_id"] <= 0: raise ValueError("Positive order_id required")
    if event.get("type") != "order.paid": raise ValueError("Unexpected event type")
    return event
def kitchen(event):
    with SessionLocal.begin() as db:
        key = "kitchen:" + event["event_id"]
        if db.get(ProcessedEvent, key): return
        if not db.get(KitchenOrder, event["order_id"]): db.add(KitchenOrder(order_id=event["order_id"]))
        db.add(ProcessedEvent(key=key))
async def run(name):
    if name not in ["kitchen", "delivery"]: raise ValueError("Unknown consumer")
    if name == "delivery":
        from delivery.store import initialize, accept_event
        initialize()
    handler = kitchen if name == "kitchen" else accept_event
    connection = await connect()
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        _, queues = await topology(channel)
        async with queues[name].iterator() as messages:
            async for message in messages:
                try:
                    event = validate(message.body)
                except (ValueError, TypeError):
                    await message.reject(requeue=False); continue
                # Finite local retry; poison messages go to DLQ after three failures.
                for attempt in range(3):
                    try:
                        await asyncio.to_thread(handler, event)
                        await message.ack(); break
                    except Exception:
                        log.exception("Consumer attempt failed")
                        if attempt == 2: await message.reject(requeue=False)
                        else: await asyncio.sleep(2 ** attempt)
if __name__ == "__main__": asyncio.run(run(sys.argv[1]))
```


## app/workers/outbox.py

Publisher восстанавливает отправку по неопубликованным строкам. Подтверждение брокера предшествует published=true; повторная отправка допустима.

```python
import asyncio
import json
import logging
import aio_pika
from sqlalchemy import select
from app.core.rabbitmq import connect, topology
from app.database import SessionLocal
from app.models import Outbox
from app.tasks.receipts import receipt
log = logging.getLogger(__name__)
async def run():
    while True:
        try:
            connection = await connect()
            async with connection:
                channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
                exchange, _ = await topology(channel)
                while True:
                    with SessionLocal.begin() as db:
                        rows = list(db.scalars(select(Outbox).where(Outbox.published.is_(False))
                            .order_by(Outbox.created_at).limit(50).with_for_update(skip_locked=True)))
                        for row in rows:
                            if row.topic == "order.created":
                                receipt.apply_async(args=[row.payload["order_id"]], task_id=row.id)
                            else:
                                await exchange.publish(aio_pika.Message(
                                    body=json.dumps(row.payload).encode(), message_id=row.id,
                                    content_type="application/json", delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                                    routing_key=row.topic, mandatory=True, timeout=5)
                            row.published = True
                    await asyncio.sleep(1)
        except Exception:
            log.exception("Outbox publication failed; pending rows retained")
            await asyncio.sleep(3)
if __name__ == "__main__": asyncio.run(run())
```


## compose.yaml

Учебный стенд из независимых процессов; БД доставки отделена от основной. Данные сохраняются в named volumes.

```yaml
x-backend: &backend
  build: .
  env_file: .env
  environment: &env
    DATABASE_URL: postgresql+psycopg2://sirius:${POSTGRES_PASSWORD}@db:5432/sirius
    REDIS_URL: redis://redis:6379/0
    RABBITMQ_URL: amqp://sirius:${RABBIT_PASSWORD}@rabbitmq:5672/
    DELIVERY_ADDRESS: delivery:50051
    DELIVERY_DATABASE_URL: postgresql+psycopg2://sirius:${POSTGRES_PASSWORD}@delivery-db:5432/delivery
    ARTIFACTS_DIR: /artifacts
    CACHE_ENABLED: ${CACHE_ENABLED:-1}
  volumes: ["receipts:/artifacts"]
  depends_on:
    db: {condition: service_healthy}
    redis: {condition: service_healthy}
    rabbitmq: {condition: service_healthy}
    delivery-db: {condition: service_healthy}
services:
  db:
    image: postgres:16-alpine
    environment: {POSTGRES_DB: sirius, POSTGRES_USER: sirius, POSTGRES_PASSWORD: "${POSTGRES_PASSWORD}"}
    volumes: ["dbdata:/var/lib/postgresql/data"]
    healthcheck: {test: [CMD-SHELL, "pg_isready -U sirius"], interval: 3s, timeout: 3s, retries: 30}
  delivery-db:
    image: postgres:16-alpine
    environment: {POSTGRES_DB: delivery, POSTGRES_USER: sirius, POSTGRES_PASSWORD: "${POSTGRES_PASSWORD}"}
    volumes: ["deliverydata:/var/lib/postgresql/data"]
    healthcheck: {test: [CMD-SHELL, "pg_isready -U sirius -d delivery"], interval: 3s, timeout: 3s, retries: 30}
  redis:
    image: redis:7-alpine
    command: [redis-server, --appendonly, "yes"]
    volumes: ["redisdata:/data"]
    healthcheck: {test: [CMD, redis-cli, ping], interval: 3s, timeout: 3s, retries: 30}
  rabbitmq:
    image: rabbitmq:4-management-alpine
    environment: {RABBITMQ_DEFAULT_USER: sirius, RABBITMQ_DEFAULT_PASS: "${RABBIT_PASSWORD}"}
    ports: ["127.0.0.1:15672:15672"]
    volumes: ["rabbitdata:/var/lib/rabbitmq"]
    healthcheck: {test: [CMD, rabbitmq-diagnostics, -q, ping], interval: 5s, timeout: 5s, retries: 30}
  api:
    <<: *backend
    ports: ["127.0.0.1:8000:8000"]
  delivery:
    <<: *backend
    command: python delivery_server.py
    ports: ["127.0.0.1:50051:50051"]
  celery:
    <<: *backend
    command: celery -A app.core.celery_app:celery_app worker --loglevel=info
  beat:
    <<: *backend
    command: celery -A app.core.celery_app:celery_app beat --loglevel=info
  flower:
    <<: *backend
    command: celery -A app.core.celery_app:celery_app flower --port=5555
    ports: ["127.0.0.1:5555:5555"]
  outbox:
    <<: *backend
    command: python -m app.workers.outbox
  kitchen:
    <<: *backend
    command: python -m app.workers.consumer kitchen
  delivery-consumer:
    <<: *backend
    command: python -m app.workers.consumer delivery
  frontend:
    build: ./frontend
    environment:
      API_URL: http://api:8000
      NEXT_PUBLIC_API_URL: http://localhost:8000
    ports: ["127.0.0.1:3000:3000"]
    depends_on: [api]
volumes:
  dbdata:
  deliverydata:
  redisdata:
  rabbitdata:
  receipts:
```


## delivery/store.py

Собственная модель и БД микросервиса. Импорта таблиц монолита здесь нет.

```python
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
```


## delivery_server.py

Реальный gRPC-сервер с проверкой служебного токена, unary-операциями и учебным server streaming.

```python
import os
import time
import hmac
from concurrent import futures
import grpc
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
from delivery.store import Delivery, Session, initialize
SECRET = os.environ["SERVICE_TOKEN"]
class Server(rpc.DeliveryServiceServicer):
    def authorize(self, context):
        supplied = dict(context.invocation_metadata()).get("x-service-token", "")
        if not hmac.compare_digest(supplied, SECRET): context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid service token")
    def AssignCourier(self, request, context):
        self.authorize(context)
        if request.order_id <= 0 or request.courier_id <= 0: context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Positive IDs required")
        try:
            with Session.begin() as db:
                row = db.scalar(select(Delivery).where(Delivery.order_id == request.order_id).with_for_update())
                if not row:
                    row = Delivery(order_id=request.order_id); db.add(row)
                if row.courier_id and row.courier_id != request.courier_id:
                    context.abort(grpc.StatusCode.ALREADY_EXISTS, "Courier already assigned")
                if row.status != "delivered": row.status = "in_progress"
                row.courier_id = request.courier_id
                db.flush()
                response = pb.AssignCourierResponse(delivery_id=row.id, status=row.status)
            return response
        except IntegrityError:
            context.abort(grpc.StatusCode.ABORTED, "Concurrent assignment; retry")
    def GetDelivery(self, request, context):
        self.authorize(context)
        with Session() as db:
            row = db.scalar(select(Delivery).where(Delivery.order_id == request.order_id))
            if not row: context.abort(grpc.StatusCode.NOT_FOUND, "Delivery not found")
            return pb.GetDeliveryResponse(id=row.id, status=row.status, courier_id=row.courier_id or 0)
    def CompleteDelivery(self, request, context):
        self.authorize(context)
        with Session.begin() as db:
            row = db.scalar(select(Delivery).where(Delivery.id == request.delivery_id).with_for_update())
            if not row: context.abort(grpc.StatusCode.NOT_FOUND, "Delivery not found")
            if not row.courier_id: context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Assign a courier first")
            row.status = "delivered"
        return pb.CompleteDeliveryResponse(status="delivered")
    def TrackDelivery(self, request, context):
        self.authorize(context)
        # Educational simulation requested in work 6, not actual GPS tracking.
        self.GetDelivery(pb.GetDeliveryRequest(order_id=request.order_id), context)
        for status in ["in_progress", "on_the_way", "delivered"]:
            if not context.is_active(): return
            yield pb.DeliveryStatus(status=status)
            time.sleep(2)
def main():
    initialize()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    rpc.add_DeliveryServiceServicer_to_server(Server(), server)
    server.add_insecure_port("[::]:50051")
    server.start(); print("Delivery gRPC listening on 50051", flush=True)
    server.wait_for_termination()
if __name__ == "__main__": main()
```


## frontend/.dockerignore

Настройка frontend и компонент карточки блюда.

```text
node_modules
.next
.env.local
```


## frontend/Dockerfile

Настройка frontend и компонент карточки блюда.

```text
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build
EXPOSE 3000
CMD ["npm", "start"]
```


## frontend/next-env.d.ts

Настройка frontend и компонент карточки блюда.

```typescript
/// <reference types="next" />
/// <reference types="next/image-types/global" />
import "./.next/types/routes.d.ts";
import "./.next/types/root-params.d.ts";

// NOTE: This file should not be edited
// see https://nextjs.org/docs/app/api-reference/config/typescript for more information.
```


## frontend/next.config.mjs

Настройка frontend и компонент карточки блюда.

```text
export default {async rewrites(){return [{source:'/menu-isr',destination:'/isr/menu'}];}};
```


## frontend/package.json

Настройка frontend и компонент карточки блюда.

```json
{"name":"sirius-food-frontend","private":true,"version":"1.0.0","scripts":{"dev":"next dev --hostname 0.0.0.0","build":"next build --webpack","start":"next start --hostname 0.0.0.0","typecheck":"tsc --noEmit"},"dependencies":{"next":"^16.0.0","react":"^19.2.0","react-dom":"^19.2.0"},"devDependencies":{"typescript":"^5.9.0","@types/node":"^22.0.0","@types/react":"^19.0.0","@types/react-dom":"^19.0.0","tailwindcss":"^4.1.0","@tailwindcss/postcss":"^4.1.0"}}
```


## frontend/postcss.config.mjs

Настройка frontend и компонент карточки блюда.

```text
export default { plugins: { "@tailwindcss/postcss": {} } };
```


## frontend/src/app/globals.css

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```css
@import "tailwindcss";
body { background: #f7f5ef; color: #17332b; font-family: Arial, sans-serif; }
main { max-width: 1000px; margin: 0 auto; padding: 3rem 1.5rem; }
h1 { font-size: 2.5rem; font-weight: 700; margin-bottom: 1.5rem; }
a { text-decoration: underline; }
button { background:#17332b; color:white; padding:.8rem 1.2rem; border-radius:.5rem; }
```


## frontend/src/app/isr/[view]/page.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
import {getMenuItems} from '@/lib/api';
import DishCard from '@/components/DishCard';
export const revalidate=60;
// Dynamic rendering on first request allows the Docker image to build without an API.
// This parameterized sibling is exposed through the rewrite in next.config.mjs.
export default async function Page(){
 const items=await getMenuItems(true);
 return <main><h1>Меню · ISR</h1><div className="grid gap-5 sm:grid-cols-2">{items.map(item=><DishCard key={item.id} item={item}/>)}</div></main>;
}

export function generateStaticParams(){return [];}
export const dynamicParams=true;
```


## frontend/src/app/isr/error.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
"use client";
import {useRouter} from 'next/navigation';
import {startTransition} from 'react';
export default function ErrorPage({reset}:{error:Error;reset:()=>void}){
 const router=useRouter();
 return <main><h1>Меню временно недоступно</h1><p className="mb-5">Проверьте соединение и повторите попытку.</p><button onClick={()=>startTransition(()=>{router.refresh();reset();})}>Попробовать снова</button></main>;
}
```


## frontend/src/app/isr/loading.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
export default function Loading(){return <main><p role="status">Загружаем меню…</p></main>;}
```


## frontend/src/app/layout.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
import type {Metadata} from 'next';
import Link from 'next/link';
import './globals.css';
export const metadata:Metadata = {title:{default:'Сириус.Еда',template:'%s | Сириус.Еда'},description:'Меню студенческой столовой'};
export default function RootLayout({children}:{children:React.ReactNode}) {
 return <html lang="ru"><body><nav className="flex gap-5 p-5 bg-white"><Link href="/menu">Меню</Link><Link href="/menu-isr">ISR</Link><Link href="/menu-csr">CSR</Link></nav>{children}</body></html>;
}
```


## frontend/src/app/menu/[id]/page.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
import type {Metadata} from 'next';
import {notFound} from 'next/navigation';
import {getMenuItem,formatPrice} from '@/lib/api';
type Props={params:Promise<{id:string}>};
export async function generateMetadata({params}:Props):Promise<Metadata>{
 const {id}=await params; const item=await getMenuItem(id);
 if(!item)return {title:'Блюдо не найдено'};
 return {title:item.name,description:`${item.name} — ${formatPrice(item.price)}`,openGraph:{title:item.name,description:'Меню Сириус.Еды',type:'website'}};
}
export default async function DishPage({params}:Props){
 const {id}=await params; const item=await getMenuItem(id);
 if(!item)notFound();
 return <main><h1>{item.name}</h1><p className="text-2xl">{formatPrice(item.price)}</p><p className="mt-4">{item.is_available?'Можно заказать в столовой':'Временно недоступно'}</p></main>;
}
```


## frontend/src/app/menu/error.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
"use client";
import {useRouter} from 'next/navigation';
import {startTransition} from 'react';
export default function ErrorPage({reset}:{error:Error;reset:()=>void}){
 const router=useRouter();
 return <main><h1>Меню временно недоступно</h1><p className="mb-5">Проверьте соединение и повторите попытку.</p><button onClick={()=>startTransition(()=>{router.refresh();reset();})}>Попробовать снова</button></main>;
}
```


## frontend/src/app/menu/loading.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
export default function Loading(){return <main><p role="status">Загружаем меню…</p></main>;}
```


## frontend/src/app/menu/not-found.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
export default function NotFound(){return <main><h1>Блюдо не найдено</h1></main>;}
```


## frontend/src/app/menu/page.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
import {getMenuItems} from '@/lib/api';
import DishCard from '@/components/DishCard';
export const dynamic = 'force-dynamic';
export const metadata = {title:'Меню', description:'Свежие блюда и цены студенческой столовой'};
export default async function MenuPage(){
 const items=await getMenuItems();
 return <main><h1>Сегодня в меню</h1><div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{items.map(item=><DishCard key={item.id} item={item}/>)}</div>{items.length===0&&<p>Меню пока пусто.</p>}</main>;
}
```


## frontend/src/app/menu-csr/page.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
"use client";
import {useEffect,useState} from 'react';
import DishCard from '@/components/DishCard';
import type {MenuItem} from '@/lib/api';
export default function Page(){
 const [items,setItems]=useState<MenuItem[]|null>(null);
 const [error,setError]=useState(false);
 useEffect(()=>{const controller=new AbortController();
 fetch(`${process.env.NEXT_PUBLIC_API_URL??'http://localhost:8000'}/menu/items`,{cache:'no-store',signal:controller.signal})
 .then(r=>{if(!r.ok)throw new Error();return r.json();}).then(setItems)
 .catch(e=>{if(e.name!=='AbortError')setError(true);});return ()=>controller.abort();},[]);
 return <main><h1>Меню · CSR</h1>{error?<p>Не удалось загрузить меню.</p>:items===null?<p>Загрузка…</p>:<div className="grid gap-5 sm:grid-cols-2">{items.map(item=><DishCard key={item.id} item={item}/>)}</div>}</main>;
}
```


## frontend/src/app/page.tsx

Страницы и границы Next.js App Router. Server Components загружают данные на сервере; use client используется для интерактивных компонентов.

```tsx
import {redirect} from 'next/navigation';
export default function Home(){redirect('/menu');}
```


## frontend/src/components/DishCard.tsx

Настройка frontend и компонент карточки блюда.

```tsx
import Link from 'next/link';
import {MenuItem,formatPrice} from '@/lib/api';
export default function DishCard({item}:{item:MenuItem}) {
  return <article className="rounded-xl bg-white p-6 shadow-sm">
    <h2 className="text-xl font-semibold"><Link href={`/menu/${item.id}`}>{item.name}</Link></h2>
    <p className="mt-3">{formatPrice(item.price)}</p>
    <p className="mt-2 text-sm">{item.is_available ? 'Есть в меню' : 'Временно недоступно'}</p>
  </article>;
}
```


## frontend/src/lib/api.ts

REST-клиент и общие типы. Серверный API_URL отделён от браузерного NEXT_PUBLIC_API_URL.

```typescript
export type MenuItem = {id:number; name:string; price:string; category_id:number; is_available:boolean};
const base = process.env.API_URL ?? 'http://127.0.0.1:8000';
export async function getMenuItems(isr = false): Promise<MenuItem[]> {
  const response = await fetch(`${base}/menu/items`, isr ? {next:{revalidate:60}} : {cache:'no-store'});
  if (!response.ok) throw new Error('Не удалось загрузить меню');
  return response.json();
}
export async function getMenuItem(id:string): Promise<MenuItem | null> {
  const response = await fetch(`${base}/menu/items/${encodeURIComponent(id)}`, {cache:'no-store'});
  if(response.status === 404) return null;
  if(!response.ok) throw new Error('Не удалось загрузить блюдо');
  return response.json();
}
export function formatPrice(value:string) {
  return new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB'}).format(Number(value));
}
```


## frontend/tsconfig.json

Настройка frontend и компонент карточки блюда.

```json
{
  "compilerOptions": {
    "target": "ES2017",
    "lib": [
      "dom",
      "dom.iterable",
      "esnext"
    ],
    "allowJs": true,
    "skipLibCheck": true,
    "strict": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "react-jsx",
    "incremental": true,
    "plugins": [
      {
        "name": "next"
      }
    ],
    "paths": {
      "@/*": [
        "./src/*"
      ]
    }
  },
  "include": [
    "next-env.d.ts",
    "**/*.ts",
    "**/*.tsx",
    ".next/types/**/*.ts",
    ".next/dev/types/**/*.ts"
  ],
  "exclude": [
    "node_modules"
  ]
}
```


## locustfile.py

Сценарий чтения меню для сравнительных прогонов с кешем и без него.

```python
from locust import HttpUser, task, between
class MenuUser(HttpUser):
    wait_time = between(0.01, 0.05)
    @task
    def menu(self): self.client.get("/menu/items")
```


## proto/delivery.proto

Контракт методов и сообщений. Из него генерируются клиентские и серверные Python-классы.

```protobuf
syntax = "proto3";
package delivery;
service DeliveryService {
  rpc AssignCourier(AssignCourierRequest) returns (AssignCourierResponse);
  rpc CompleteDelivery(CompleteDeliveryRequest) returns (CompleteDeliveryResponse);
  rpc GetDelivery(GetDeliveryRequest) returns (GetDeliveryResponse);
  rpc TrackDelivery(TrackDeliveryRequest) returns (stream DeliveryStatus);
}
message AssignCourierRequest { int32 order_id = 1; int32 courier_id = 2; }
message AssignCourierResponse { int32 delivery_id = 1; string status = 2; }
message CompleteDeliveryRequest { int32 delivery_id = 1; }
message CompleteDeliveryResponse { string status = 1; }
message GetDeliveryRequest { int32 order_id = 1; }
message GetDeliveryResponse { int32 id = 1; string status = 2; int32 courier_id = 3; }
message TrackDeliveryRequest { int32 order_id = 1; }
message DeliveryStatus { string status = 1; }
```


## pytest.ini

Конфигурация зависимостей, сборки или тестового запуска; используется командами из README.

```text
[pytest]
pythonpath = .
testpaths = tests
```


## requirements.txt

Конфигурация зависимостей, сборки или тестового запуска; используется командами из README.

```text
fastapi==0.141.1
uvicorn==0.52.1
sqlalchemy==2.1.9
psycopg2-binary==2.9.13
redis==8.2.0
celery==5.7.0
flower==2.2.0
bcrypt==5.0.0
PyJWT==2.13.0
email-validator==2.4.0
python-multipart==0.0.32
pydantic-settings==2.15.0
grpcio==1.85.4
grpcio-tools==1.85.4
aio-pika==10.2.3
reportlab==4.4.9
pytest==9.2.0
httpx==0.28.1
fakeredis[lua]==2.41.0
locust==2.47.0
```


## scripts/benchmark.py

Команды подготовки, серверного потока и воспроизводимого сравнения времени.

```python
"""Run inside the api container: python -m scripts.benchmark --token TOKEN."""
import argparse
import json
import statistics
import time
import httpx
from app.tasks.receipts import write_receipt
p=argparse.ArgumentParser();p.add_argument('--token',required=True);p.add_argument('--base',default='http://localhost:8000');p.add_argument('--runs',type=int,default=3);a=p.parse_args()
result={}
with httpx.Client(base_url=a.base,headers={'Authorization':'Bearer '+a.token},timeout=120) as client:
    for mode in ['background','synchronous']:
        times=[]
        for _ in range(a.runs):
            start=time.perf_counter()
            r=client.post('/orders/create',json={'item_id':1,'quantity':1});r.raise_for_status()
            if mode=='synchronous':write_receipt(r.json()['order_id'])
            times.append(round((time.perf_counter()-start)*1000,2))
        result[mode]={'milliseconds':times,'median_ms':statistics.median(times)}
print(json.dumps(result,indent=2))
```


## scripts/init_db.py

Команды подготовки, серверного потока и воспроизводимого сравнения времени.

```python
from app.database import Base, engine
from app import models
Base.metadata.create_all(engine)
print("Schema ready")
```


## scripts/track.py

Команды подготовки, серверного потока и воспроизводимого сравнения времени.

```python
import os, sys
import grpc
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
with grpc.insecure_channel(os.getenv("DELIVERY_ADDRESS", "localhost:50051")) as channel:
    stream = rpc.DeliveryServiceStub(channel).TrackDelivery(
        pb.TrackDeliveryRequest(order_id=int(sys.argv[1])), timeout=15,
        metadata=(("x-service-token", os.environ["SERVICE_TOKEN"]),))
    for status in stream: print(status.status)
```


## seed.py

Идемпотентное заполнение демонстрационных пользователей и блюд; пароль берётся из окружения.

```python
import os
from decimal import Decimal
from sqlalchemy import select
from app.database import SessionLocal, Base, engine
from app.models import User, MenuItem
from app.core.security import hash_password
Base.metadata.create_all(engine)
with SessionLocal.begin() as db:
    for role, name in [("student", "student"), ("student", "student2"), ("admin", "admin"), ("cook", "cook"), ("courier", "courier")]:
        email = name + "@example.com"
        if not db.scalar(select(User).where(User.email == email)):
            db.add(User(name=name, email=email, role=role, balance=Decimal("5000.00"),
                        password_hash=hash_password(os.environ["SEED_PASSWORD"])))
    if not db.scalar(select(MenuItem.id).limit(1)):
        for name, price in [("Сырники", 150), ("Борщ", 180), ("Плов", 230), ("Салат", 100), ("Компот", 60)]:
            db.add(MenuItem(name=name, price=price, category_id=1, is_available=True))
print("Seed complete; demo users: student, student2, admin, cook, courier @example.com")
```


## tests/conftest.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
import os
os.environ.setdefault("JWT_SECRET", "test-secret-at-least-thirty-two-characters")
os.environ.setdefault("SERVICE_TOKEN", "test-service-secret")
os.environ.setdefault("DATABASE_URL", "sqlite://")
import pytest
import fakeredis
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.database import Base, get_db
from app import models
from app.core.security import hash_password, token
@pytest.fixture
def db():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(engine,expire_on_commit=False)() as s:
        s.add_all([models.User(id=i,name=f"user{i}",email=f"u{i}@example.com",password_hash=hash_password("password123"),role=role,balance=1000)
                   for i,role in [(1,"student"),(2,"student"),(3,"admin"),(4,"courier")]])
        s.add(models.MenuItem(id=1,name="Сырники",price=150,category_id=1,is_available=True));s.commit()
        yield s
    engine.dispose()
@pytest.fixture
def cache(): return fakeredis.FakeRedis(decode_responses=True)
@pytest.fixture
def client(db,cache,monkeypatch):
    import app.modules.menu.repository as menu
    import app.core.rate_limit as rate
    monkeypatch.setattr(menu,"redis",cache);monkeypatch.setattr(rate,"redis",cache)
    from app.main import app
    app.dependency_overrides[get_db]=lambda:db
    # No context manager: startup warmup is independently tested through the repository.
    yield TestClient(app)
    app.dependency_overrides.clear()
@pytest.fixture
def auth(): return lambda uid:{"Authorization":"Bearer "+token(uid)}
```


## tests/test_cache.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
from decimal import Decimal
from app.modules.menu.repository import MenuRepository
from app.models import MenuItem
def test_cache_hit_and_invalidation(db,cache,monkeypatch):
    r=MenuRepository(db,cache);data=r.get_all();assert data[0]['name']=='Сырники'
    assert 290<=cache.ttl('menu:all')<=300
    original=r._query
    monkeypatch.setattr(r,'_query',lambda *_: (_ for _ in ()).throw(AssertionError('DB queried on cache hit')))
    assert r.get_all()==data
    monkeypatch.setattr(r,'_query',original)
    r.get_all(1);assert 590<=cache.ttl('menu:category:1')<=600
    r.save({'name':'New','price':Decimal('170'),'category_id':2,'is_available':True},1)
    assert cache.get('menu:all') is None and cache.get('menu:category:1') is None
    assert r.get_all()[0]['name']=='New'
def test_redis_failure_read_fallback(db):
    from redis.exceptions import ConnectionError
    class Broken:
        def get(self,key):raise ConnectionError()
    assert MenuRepository(db,Broken()).get_all()[0]['id']==1
def test_stampede_single_loader(cache):
    import time
    from concurrent.futures import ThreadPoolExecutor
    r=MenuRepository(None,cache)
    calls=[]
    def load(category=None):
        calls.append(1);time.sleep(.1);return [{'id':1}]
    r._query=load
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda _:r.get_all(),range(8)))
    assert len(calls)==1 and all(x==[{'id':1}] for x in results)
```


## tests/test_events.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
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
```


## tests/test_grpc.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
from concurrent import futures
import grpc
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
from delivery.store import Base
from delivery_server import Server
@pytest.fixture
def stub(monkeypatch):
    import delivery_server
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine);monkeypatch.setattr(delivery_server,'Session',sessionmaker(engine))
    server=grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    rpc.add_DeliveryServiceServicer_to_server(Server(),server)
    port=server.add_insecure_port('127.0.0.1:0');server.start()
    with grpc.insecure_channel(f'127.0.0.1:{port}') as channel:yield rpc.DeliveryServiceStub(channel)
    server.stop(0).wait();engine.dispose()
META=(('x-service-token','test-service-secret'),)
def test_grpc_roundtrip(stub):
    assigned=stub.AssignCourier(pb.AssignCourierRequest(order_id=1,courier_id=4),metadata=META,timeout=3)
    again=stub.AssignCourier(pb.AssignCourierRequest(order_id=1,courier_id=4),metadata=META,timeout=3)
    assert assigned.delivery_id==again.delivery_id
    assert stub.GetDelivery(pb.GetDeliveryRequest(order_id=1),metadata=META,timeout=3).courier_id==4
    assert stub.CompleteDelivery(pb.CompleteDeliveryRequest(delivery_id=assigned.delivery_id),metadata=META,timeout=3).status=='delivered'
def test_grpc_requires_token(stub):
    with pytest.raises(grpc.RpcError) as e:stub.GetDelivery(pb.GetDeliveryRequest(order_id=1),timeout=3)
    assert e.value.code()==grpc.StatusCode.UNAUTHENTICATED
```


## tests/test_orders.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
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
```


## tests/test_security.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
def test_unauthorized(client):
    assert client.post('/orders/create',json={'item_id':1,'quantity':1}).status_code==401
def test_wrong_role(client,auth):
    assert client.get('/kitchen/orders',headers=auth(1)).status_code==403
def test_foreign_order(client,auth):
    oid=client.post('/orders/create',json={'item_id':1,'quantity':1},headers=auth(1)).json()['order_id']
    assert client.post(f'/orders/{oid}/cancel',headers=auth(2)).status_code==403
def test_rate_limit(client):
    for _ in range(5):
        assert client.post('/auth/login',data={'username':'u1@example.com','password':'wrong'}).status_code==401
    assert client.post('/auth/login',data={'username':'u1@example.com','password':'wrong'}).status_code==429
def test_payload_cannot_impersonate(client,auth):
    assert client.post('/orders/create',json={'item_id':1,'quantity':1,'user_id':2},headers=auth(1)).status_code==422
def test_login_and_registration(client):
    r=client.post('/users/register',json={'name':'New','email':'new@example.com','password':'password123'})
    assert r.status_code==201 and r.json()['role']=='student' and 'password_hash' not in r.json()
    assert client.post('/auth/login',data={'username':'new@example.com','password':'password123'}).status_code==200
def test_menu_protected(client,auth):
    assert client.post('/menu/items',json={'name':'Soup','price':'30'},headers=auth(1)).status_code==403
    assert client.post('/menu/items',json={'name':'Soup','price':'30'},headers=auth(3)).status_code==201
def test_foreign_delivery_before_rpc(client,auth):
    oid=client.post('/orders/create',json={'item_id':1,'quantity':1},headers=auth(1)).json()['order_id']
    assert client.get(f'/delivery/{oid}',headers=auth(2)).status_code==403
```


## tests/test_tasks.py

Автоматическая проверка поведения. Изоляция SQLite/fakeredis не заменяет интеграционные проверки PostgreSQL/RabbitMQ.

```python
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
```
