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
