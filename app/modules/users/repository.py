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
