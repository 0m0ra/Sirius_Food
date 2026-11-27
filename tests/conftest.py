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
